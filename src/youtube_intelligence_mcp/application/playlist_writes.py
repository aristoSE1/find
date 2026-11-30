"""Guarded, single-use playlist writes for S2-05."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from ..domain.errors import DomainError, ErrorCode
from ..domain.owner import AuthenticatedOwnerContext
from ..persistence import PlaylistProposal, ProposalStatus, SqliteStore
from ..providers import (
    CreatePlaylistCommand,
    InsertPlaylistItemCommand,
    PlaylistWriteProvider,
    ProviderFailure,
    ProviderOperation,
    QuotaBudget,
    QuotaEstimate,
    QuotaPolicy,
)

_DEFAULT_PLAYLIST_TITLE = "YouTube Intelligence Playlist"
_SUPPORTED_PRIVACY = frozenset({"private", "public", "unlisted"})


@dataclass(frozen=True)
class PlaylistConfirmation:
    """An explicit confirmation bound to one persisted proposal version.

    Authorization context deliberately is not part of this transport-facing value.
    """

    proposal_id: str
    content_hash: str
    confirmed: bool


@dataclass(frozen=True)
class PlaylistWriteResult:
    """Safe summary returned after all ordered inserts succeed."""

    proposal_id: str
    playlist_id: str
    playlist_url: str
    inserted_video_ids: tuple[str, ...]
    quota: QuotaEstimate


@dataclass(frozen=True)
class PreparedPlaylistWrite:
    """A validated snapshot and whole-workflow quota estimate; not a write capability."""

    proposal: PlaylistProposal
    quota: QuotaEstimate


class PlaylistWriteService:
    """Consumes a confirmed proposal once and records every write outcome."""

    def __init__(
        self,
        store: SqliteStore,
        provider: PlaylistWriteProvider,
        quota_policy: QuotaPolicy,
        now: Callable[[], datetime],
        authenticated_owner: AuthenticatedOwnerContext,
    ) -> None:
        self._store = store
        self._provider = provider
        self._quota_policy = quota_policy
        self._now = now
        self._authenticated_owner = authenticated_owner

    def prepare(
        self,
        confirmation: PlaylistConfirmation,
        budget: QuotaBudget,
    ) -> PreparedPlaylistWrite:
        """Validate and estimate the whole write without mutating state or calling a provider."""
        proposal = self._require_matching_confirmation(confirmation)
        _playlist_fields(proposal)
        quota = self._quota_policy.preflight(
            (ProviderOperation.PLAYLIST_CREATE,)
            + (ProviderOperation.PLAYLIST_ITEM_INSERT,) * len(proposal.ordered_video_ids),
            budget,
        )
        return PreparedPlaylistWrite(proposal, quota)

    def create(
        self,
        confirmation: PlaylistConfirmation,
        budget: QuotaBudget,
    ) -> PlaylistWriteResult:
        """Create exactly one confirmed proposal without retrying write calls."""
        prepared = self.prepare(confirmation, budget)
        proposal, quota = prepared.proposal, prepared.quota
        title, privacy = _playlist_fields(proposal)
        active_proposal = self._store.begin_proposal_operation(proposal.proposal_id, self._now())
        outcomes: dict[str, Any] = {"items": []}

        try:
            playlist = self._provider.create_playlist(
                CreatePlaylistCommand(self._authenticated_owner.value, title, privacy)
            )
        except ProviderFailure as error:
            outcomes["playlist"] = _failed_outcome(error)
            self._record_partial(active_proposal, outcomes)
            raise _write_failure_error(active_proposal.proposal_id, outcomes, error) from error
        except Exception as error:
            outcomes["playlist"] = {"status": "unknown"}
            self._record_partial(active_proposal, outcomes)
            raise _partial_write_error(active_proposal.proposal_id, outcomes) from error

        outcomes["playlist"] = {
            "status": "created",
            "playlist_id": playlist.playlist_id,
            "playlist_url": playlist.playlist_url,
        }
        self._checkpoint(active_proposal, outcomes)
        inserted_video_ids: list[str] = []
        for video_id in active_proposal.ordered_video_ids:
            try:
                item = self._provider.insert_playlist_item(
                    InsertPlaylistItemCommand(
                        self._authenticated_owner.value,
                        playlist.playlist_id,
                        video_id,
                    )
                )
            except ProviderFailure as error:
                outcomes["items"].append({"video_id": video_id, **_failed_outcome(error)})
                self._record_partial(active_proposal, outcomes)
                raise _write_failure_error(active_proposal.proposal_id, outcomes, error) from error
            except Exception as error:
                outcomes["items"].append({"video_id": video_id, "status": "unknown"})
                self._record_partial(active_proposal, outcomes)
                raise _partial_write_error(active_proposal.proposal_id, outcomes) from error
            outcomes["items"].append(
                {
                    "video_id": video_id,
                    "status": "inserted",
                    "playlist_item_id": item.playlist_item_id,
                }
            )
            inserted_video_ids.append(video_id)
            self._checkpoint(active_proposal, outcomes)

        self._store.record_proposal_outcomes(active_proposal.proposal_id, outcomes, completed=True)
        return PlaylistWriteResult(
            active_proposal.proposal_id,
            playlist.playlist_id,
            playlist.playlist_url,
            tuple(inserted_video_ids),
            quota,
        )

    def _require_matching_confirmation(
        self, confirmation: PlaylistConfirmation
    ) -> PlaylistProposal:
        proposal = self._store.get_proposal(confirmation.proposal_id)
        now = self._now()
        if proposal is None:
            raise DomainError(
                ErrorCode.PROPOSAL_MISSING,
                "The playlist proposal was not found.",
                "Create a new proposal before retrying.",
            )
        if proposal.status is ProposalStatus.EXPIRED or (
            proposal.status is ProposalStatus.PENDING and proposal.expires_at <= now
        ):
            raise DomainError(
                ErrorCode.PROPOSAL_EXPIRED,
                "The playlist proposal has expired.",
                "Create a new proposal before retrying.",
            )
        if proposal.status is not ProposalStatus.PENDING:
            raise DomainError(
                ErrorCode.PROPOSAL_CONSUMED,
                "The playlist proposal has already been consumed.",
                "Create a new proposal before retrying.",
            )
        if (
            confirmation.confirmed is not True
            or confirmation.content_hash != proposal.content_hash
            or proposal.owner_context != self._authenticated_owner.value
        ):
            raise DomainError(
                ErrorCode.CONFIRMATION_MISMATCH,
                "The confirmation does not match the current playlist proposal.",
                "Review the displayed proposal and explicitly confirm its ID and content hash.",
            )
        return proposal

    def _record_partial(self, proposal: PlaylistProposal, outcomes: dict[str, Any]) -> None:
        self._store.record_proposal_outcomes(proposal.proposal_id, outcomes, completed=False)

    def _checkpoint(self, proposal: PlaylistProposal, outcomes: dict[str, Any]) -> None:
        self._store.checkpoint_proposal_outcomes(proposal.proposal_id, outcomes)


def _playlist_fields(proposal: PlaylistProposal) -> tuple[str, str]:
    title = proposal.constraints.get("title", _DEFAULT_PLAYLIST_TITLE)
    privacy = proposal.constraints.get("privacy", "private")
    if not isinstance(title, str) or not title.strip():
        raise DomainError(
            ErrorCode.VALIDATION_ERROR,
            "The persisted playlist title is invalid.",
            "Create a new proposal with a non-empty playlist title.",
            {"field": "title"},
        )
    if privacy not in _SUPPORTED_PRIVACY:
        raise DomainError(
            ErrorCode.VALIDATION_ERROR,
            "The persisted playlist privacy setting is invalid.",
            "Create a new proposal with private, unlisted, or public privacy.",
            {"field": "privacy"},
        )
    return title.strip(), privacy


def _failed_outcome(error: ProviderFailure) -> dict[str, str]:
    status = "unknown" if error.is_transient else "failed"
    return {"status": status, "failure_code": error.kind.value}


def _partial_write_error(proposal_id: str, outcomes: dict[str, Any]) -> DomainError:
    return DomainError(
        ErrorCode.PARTIAL_WRITE,
        "The playlist write stopped before all proposed operations completed.",
        "Review the recorded outcomes and create a new proposal for any recovery action.",
        {"proposal_id": proposal_id, "outcomes": outcomes},
    )


def _write_failure_error(
    proposal_id: str, outcomes: dict[str, Any], error: ProviderFailure
) -> DomainError:
    if error.kind.value == "youtube_signup_required":
        return DomainError(
            ErrorCode.YOUTUBE_SIGNUP_REQUIRED,
            "The authorized Google account needs a YouTube channel before it can create playlists.",
            "Create or enable a YouTube channel, then create a new proposal.",
            {"proposal_id": proposal_id, "outcomes": outcomes},
        )
    return _partial_write_error(proposal_id, outcomes)
