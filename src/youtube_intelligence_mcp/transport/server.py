"""Deterministic MCP capability registration and composition root for S2-07."""

from __future__ import annotations

import hashlib
import json
import re
import time
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from itertools import count
from typing import Any, Protocol

from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ResourceNotFoundError, ToolError

from ..application import (
    AuthenticatedOwnerContext,
    InMemoryDiagnosticSink,
    PlaylistConfirmation,
    PlaylistWriteService,
    PreferenceRecommendationService,
    PublicReadCoordinator,
    PublicReadOperationsConfig,
    VideoCandidateDiscoveryConfig,
    VideoCandidateDiscoveryService,
    VideoDiscoveryService,
)
from ..application.channel_discovery import ChannelRead, find_channels
from ..credentials import (
    AuthorizationState,
    CredentialAuthorization,
    CredentialStore,
    FakeCredentialStore,
    OAuthScope,
)
from ..domain.channel_references import channel_reference
from ..domain.contracts import (
    validate_enum,
    validate_identifier,
    validate_integer,
    validate_text,
)
from ..domain.errors import DomainError, ErrorCode, provider_failure_error
from ..persistence import PlaylistProposal, SqliteStore
from ..providers import (
    CreatedPlaylist,
    CreatedPlaylistItem,
    FakePlaylistWriteProvider,
    FakeYouTubeProvider,
    PreflightedReadExecutor,
    ProviderFailure,
    ProviderOperation,
    ProviderRequest,
    ProviderResponse,
    QuotaBudget,
    QuotaPolicy,
    RetryExecutor,
    RetryPolicy,
    YouTubeProvider,
)
from ..providers.channel_data import fixture_channel_api

_SUPPORTED_PRIVACY = frozenset({"private", "public", "unlisted"})


def _synthetic_correlation_ids() -> Callable[[], str]:
    values = count(1)
    return lambda: f"mcp-correlation-{next(values)}"


class _NoopClock:
    """Default retry clock for a single-attempt offline composition."""

    def sleep(self, seconds: float) -> None:
        del seconds


def _default_video_provider() -> FakeYouTubeProvider:
    """Return deterministic normalized metadata for the offline MCP fixture."""

    def response_for(request: ProviderRequest) -> ProviderResponse:
        if request.operation is ProviderOperation.AUTHORIZED_LIBRARY:
            return ProviderResponse(
                records=({"title": "Distributed systems", "tags": ["algorithms", "systems"]},)
            )
        if request.operation is ProviderOperation.VIDEO_METADATA:
            return ProviderResponse(
                records=(
                    {
                        "title": "Distributed algorithms",
                        "description": "Deterministic local systems",
                        "tags": ["algorithms", "systems"],
                        "channel_title": "Engineering Studio",
                        "category_id": "28",
                    },
                )
            )
        return ProviderResponse(
            records=(
                {
                    "video_id": "aaaaaaaaaaa",
                    "title": "Deterministic algorithms",
                    "description": "Local systems",
                    "tags": ["algorithms"],
                    "channel_title": "Engineering Studio",
                    "category_id": "28",
                },
                {
                    "video_id": "bbbbbbbbbbb",
                    "title": "Gardening basics",
                    "available": False,
                },
            )
        )

    return FakeYouTubeProvider(default_response=response_for)


class CapabilityProvider(Protocol):
    """Provider-neutral read seam consumed by MCP handlers."""

    def find_similar_videos(self, video_id: str, limit: int) -> Sequence[Mapping[str, Any]]: ...

    def analyze_engagement(self, video_id: str) -> Mapping[str, Any]: ...


class Ranker(Protocol):
    """Deterministic local scoring seam."""

    def rank(
        self, records: Sequence[Mapping[str, Any]], limit: int
    ) -> tuple[Mapping[str, Any], ...]: ...


class ProposalReader(Protocol):
    """Read-only proposal view seam used by the resource handler."""

    def get_proposal(self, proposal_id: str) -> PlaylistProposal | None: ...


@dataclass(frozen=True)
class CapabilityCall:
    """Synthetic fake-provider call record with no raw provider payload."""

    operation: str
    argument: str
    limit: int | None = None


@dataclass
class FakeCapabilityProvider:
    """Offline provider fixture used by the default composition root and harness."""

    calls: list[CapabilityCall] = field(default_factory=list)
    video_records: tuple[Mapping[str, Any], ...] = (
        {"video_id": "video-alpha", "title": "Deterministic algorithms", "score": 0.92},
        {"video_id": "video-beta", "title": "Local-first systems", "score": 0.81},
    )

    def find_similar_videos(self, video_id: str, limit: int) -> Sequence[Mapping[str, Any]]:
        self.calls.append(CapabilityCall("find_similar_videos", video_id, limit))
        return self.video_records[:limit]

    def analyze_engagement(self, video_id: str) -> Mapping[str, Any]:
        self.calls.append(CapabilityCall("analyze_engagement", video_id))
        return {
            "video_id": video_id,
            "sample_size": 0,
            "summary": "Synthetic engagement analysis; no live provider was contacted.",
        }


@dataclass(frozen=True)
class DeterministicRanker:
    """Stable score/id ordering for synthetic and future normalized records."""

    def rank(
        self, records: Sequence[Mapping[str, Any]], limit: int
    ) -> tuple[Mapping[str, Any], ...]:
        return tuple(
            sorted(
                records,
                key=lambda record: (
                    -float(record.get("score", 0)),
                    str(record.get("video_id", record.get("channel_id", ""))),
                ),
            )[:limit]
        )


@dataclass
class MCPDependencies:
    """All transport seams are injectable; defaults remain deterministic and offline."""

    provider: CapabilityProvider = field(default_factory=FakeCapabilityProvider)
    video_provider: YouTubeProvider = field(default_factory=_default_video_provider)
    credential_store: CredentialStore = field(
        default_factory=lambda: FakeCredentialStore(
            authorizations={
                "synthetic-owner": CredentialAuthorization(
                    AuthorizationState.ACTIVE, frozenset({OAuthScope.YOUTUBE_READONLY})
                )
            }
        )
    )
    video_discovery: VideoDiscoveryService = field(default_factory=VideoDiscoveryService)
    ranker: Ranker = field(default_factory=DeterministicRanker)
    store: SqliteStore = field(default_factory=lambda: SqliteStore(":memory:"))
    quota_policy: QuotaPolicy = field(
        default_factory=lambda: QuotaPolicy(
            {
                ProviderOperation.VIDEO_METADATA: 1,
                ProviderOperation.CHANNEL_METADATA: 1,
                ProviderOperation.CHANNEL_UPLOADS: 1,
                ProviderOperation.VIDEO_SEARCH: 1,
                ProviderOperation.CHANNEL_SEARCH: 1,
                ProviderOperation.AUTHORIZED_LIBRARY: 1,
                ProviderOperation.PLAYLIST_CREATE: 50,
                ProviderOperation.PLAYLIST_ITEM_INSERT: 50,
            }
        )
    )
    now: Callable[[], datetime] = field(default=lambda: datetime.now(UTC))
    monotonic_ms: Callable[[], int] = field(default=lambda: time.monotonic_ns() // 1_000_000)
    public_read_config: PublicReadOperationsConfig = field(
        default_factory=PublicReadOperationsConfig
    )
    diagnostics: InMemoryDiagnosticSink = field(default_factory=InMemoryDiagnosticSink)
    authenticated_owner: AuthenticatedOwnerContext = field(
        default_factory=lambda: AuthenticatedOwnerContext("synthetic-owner")
    )
    read_budget_units: int = 100
    maximum_video_candidates: int = 25
    correlation_ids: Callable[[], str] = field(default_factory=_synthetic_correlation_ids)
    playlist_provider_factory: Callable[[tuple[str, ...]], Any] | None = None

    channel_read: ChannelRead = fixture_channel_api
    maximum_channel_candidates: int = 10
    channel_upload_sample: int = 3


class MCPServerComposition:
    """Builds one SDK server over an explicit dependency bundle."""

    def __init__(self, dependencies: MCPDependencies) -> None:
        self.dependencies = dependencies
        self._public_reads = PublicReadCoordinator(
            dependencies.store,
            dependencies.quota_policy,
            dependencies.now,
            dependencies.monotonic_ms,
            dependencies.diagnostics,
            dependencies.public_read_config,
        )
        self.server = MCPServer(
            "youtube-video-intelligence",
            version="0.1.0",
            instructions="Local-first YouTube intelligence with confirmation-gated writes.",
        )
        self._proposal_ids = count(1)
        self._register_tools()
        self._register_resources()

    def _register_tools(self) -> None:
        @self.server.tool(
            name="find_similar_videos",
            description=(
                "Find deterministic similar-video candidates from a YouTube video ID or URL."
            ),
            structured_output=True,
        )
        def find_similar_videos(video_reference: str, limit: int = 10) -> dict[str, Any]:
            correlation_id = self.dependencies.correlation_ids()
            return self._guarded(
                lambda: self._find_similar_videos(video_reference, limit, correlation_id),
                operation_name="find_similar_videos",
                correlation_id=correlation_id,
            )

        @self.server.tool(
            name="find_similar_channels",
            description="Rank channels from a channel ID, @handle or HTTPS YouTube channel URL.",
            structured_output=True,
        )
        def find_similar_channels(source_url: str, limit: int = 10) -> dict[str, Any]:
            correlation_id = self.dependencies.correlation_ids()
            return self._guarded(
                lambda: self._find_similar_channels(source_url, limit, correlation_id),
                operation_name="find_similar_channels",
                correlation_id=correlation_id,
            )

        @self.server.tool(
            name="recommend_videos",
            description=(
                "Return bounded recommendations from authorized local library signals and "
                "eligible public candidates."
            ),
            structured_output=True,
        )
        def recommend_videos(topic: str, limit: int = 10) -> dict[str, Any]:
            return self._guarded(
                lambda: self._recommend_videos(topic, limit), operation_name="recommend_videos"
            )

        @self.server.tool(
            name="analyze_engagement",
            description="Return a normalized engagement analysis for one YouTube video ID.",
            structured_output=True,
        )
        def analyze_engagement(video_id: str) -> dict[str, Any]:
            return self._read(
                "analyze_engagement",
                ProviderOperation.VIDEO_METADATA,
                lambda: dict(
                    self.dependencies.provider.analyze_engagement(
                        validate_identifier(
                            video_id,
                            field="video_id",
                            pattern=re.compile(r"[A-Za-z0-9_-]{1,64}"),
                            accepted_format="a bounded YouTube video identifier",
                            example="video-alpha",
                        )
                    )
                ),
            )

        @self.server.tool(
            name="plan_playlist",
            description="Persist an immutable playlist proposal without contacting Google.",
            structured_output=True,
        )
        def plan_playlist(
            video_ids: list[str],
            title: str = "YouTube Intelligence Playlist",
            privacy: str = "private",
            expires_in_seconds: int = 300,
        ) -> dict[str, Any]:
            return self._guarded(
                lambda: self._plan_playlist(video_ids, title, privacy, expires_in_seconds)
            )

        @self.server.tool(
            name="create_playlist",
            description=(
                "Create one explicitly confirmed playlist proposal through the injected write seam."
            ),
            structured_output=True,
        )
        def create_playlist(
            proposal_id: str,
            content_hash: str,
            confirmed: bool,
        ) -> dict[str, Any]:
            return self._guarded(
                lambda: self._create_playlist(proposal_id, content_hash, confirmed)
            )

    def _register_resources(self) -> None:
        @self.server.resource(
            "youtube://quota/status",
            name="quota_status",
            description="Read-only local quota budget and configured operation costs.",
            mime_type="application/json",
        )
        def quota_status() -> str:
            return json.dumps(
                {
                    "offline": self.dependencies.channel_read is fixture_channel_api,
                    "public_reads": self._public_reads.quota_status(),
                },
                sort_keys=True,
            )

        @self.server.resource(
            "youtube://proposals/{proposal_id}",
            name="proposal",
            description="Read-only bounded view of one local playlist proposal.",
            mime_type="application/json",
        )
        def proposal(proposal_id: str) -> str:
            normalized_id = validate_text(proposal_id, field="proposal_id", max_length=128)
            value = self.dependencies.store.get_proposal(normalized_id)  # type: ignore[attr-defined]
            if value is None:
                raise ResourceNotFoundError("The playlist proposal was not found.")
            return json.dumps(_proposal_view(value), sort_keys=True)

    def _read(
        self,
        operation_name: str,
        operation: ProviderOperation,
        action: Callable[[], dict[str, Any]],
    ) -> dict[str, Any]:
        return self._guarded(
            lambda: self._preflight_read(operation, action), operation_name=operation_name
        )

    def _find_similar_videos(
        self, video_reference: object, limit: object, correlation_id: str
    ) -> dict[str, Any]:
        request = self.dependencies.video_discovery.prepare(video_reference, limit)
        # Each bounded read can consume quota on every retry, as in the shared
        # executor retry preflight on codex/fix-single-read-quota-retries.
        operations = (ProviderOperation.VIDEO_METADATA, ProviderOperation.VIDEO_SEARCH) * 3
        calls = 0

        def recorder(operation: ProviderOperation) -> None:
            pass

        def set_recorder(value: Callable[[ProviderOperation], None]) -> None:
            nonlocal recorder
            recorder = value

        class RecordedProvider:
            def execute_read(inner_self, provider_request: ProviderRequest) -> ProviderResponse:
                nonlocal calls
                recorder(provider_request.operation)
                calls += 1
                return self.dependencies.video_provider.execute_read(provider_request)

        def action() -> tuple[dict[str, Any], int]:
            executor = PreflightedReadExecutor(
                provider=RecordedProvider(),
                quota_policy=self.dependencies.quota_policy,
                retry_executor=RetryExecutor(
                    policy=RetryPolicy(3, 0, 0), clock=_NoopClock(), jitter=lambda delay: delay
                ),
            )
            result = VideoCandidateDiscoveryService(
                executor,
                VideoCandidateDiscoveryConfig(
                    remaining_budget=self.dependencies.read_budget_units,
                    maximum_candidates=self.dependencies.maximum_video_candidates,
                ),
            ).find(request)
            payload = {
                "video_reference": result.similarity.source_video_id,
                "estimated_quota_units": result.quota.estimated_units,
                "items": [
                    {
                        "video_id": match.video_id,
                        "score": match.score,
                        "explanation": list(match.explanation),
                    }
                    for match in result.similarity.matches[: request.limit]
                ],
            }
            return payload, calls

        outcome = self._public_reads.execute(
            correlation_id=correlation_id,
            namespace=f"public-video-l{request.limit}-c{self.dependencies.maximum_video_candidates}",
            canonical_entity_id=request.video_id,
            operations=operations,
            action=action,
            provider_calls=lambda: calls,
            set_attempt_recorder=set_recorder,
            workflow_budget=self.dependencies.read_budget_units,
        )
        return {**outcome.payload, "diagnostics": outcome.diagnostic.as_dict()}

    def _find_similar_channels(
        self, source_url: object, limit: object, correlation_id: str
    ) -> dict[str, Any]:
        deps = self.dependencies
        selector, reference = channel_reference(source_url)
        normalized_limit = _limit(limit)
        operations = _channel_operations(
            deps.maximum_channel_candidates, deps.channel_upload_sample
        )
        calls = 0

        def recorder(operation: ProviderOperation) -> None:
            pass

        def set_recorder(value: Callable[[ProviderOperation], None]) -> None:
            nonlocal recorder
            recorder = value

        def counted_read(resource: str, parameters: dict[str, str | int]) -> list[dict[str, Any]]:
            nonlocal calls
            calls += 1
            recorder(
                {
                    "channels": ProviderOperation.CHANNEL_METADATA,
                    "search": ProviderOperation.CHANNEL_SEARCH,
                    "playlistItems": ProviderOperation.CHANNEL_UPLOADS,
                    "videos": ProviderOperation.VIDEO_METADATA,
                }[resource]
            )
            return deps.channel_read(resource, parameters)

        def action() -> tuple[dict[str, Any], int]:
            result = find_channels(
                counted_read,
                deps.quota_policy,
                deps.read_budget_units,
                str(source_url),
                normalized_limit,
                deps.maximum_channel_candidates,
                deps.channel_upload_sample,
            )
            return result, calls

        outcome = self._public_reads.execute(
            correlation_id=correlation_id,
            namespace=f"public-channel-l{normalized_limit}-c{deps.maximum_channel_candidates}-s{deps.channel_upload_sample}",
            canonical_entity_id=reference if selector == "id" else "alias-bypass",
            operations=operations,
            action=action,
            provider_calls=lambda: calls,
            cache_enabled=selector == "id" and source_url == reference,
            set_attempt_recorder=set_recorder,
            workflow_budget=deps.read_budget_units,
        )
        return {**outcome.payload, "diagnostics": outcome.diagnostic.as_dict()}

    def _recommend_videos(self, topic: object, limit: object) -> dict[str, Any]:
        validated_topic = validate_text(topic, field="topic", max_length=256)
        executor = PreflightedReadExecutor(
            provider=self.dependencies.video_provider,
            quota_policy=self.dependencies.quota_policy,
            retry_executor=RetryExecutor(
                policy=RetryPolicy(3, 0, 0),
                clock=_NoopClock(),
                jitter=lambda delay: delay,
            ),
        )
        result = PreferenceRecommendationService(
            self.dependencies.credential_store,
            self.dependencies.authenticated_owner,
            executor,
            self.dependencies.read_budget_units,
        ).recommend(validated_topic, _limit(limit))
        return {
            "topic": validated_topic,
            "estimated_quota_units": result.quota.estimated_units,
            "items": list(result.items),
        }

    def _preflight_read(
        self, operation: ProviderOperation, action: Callable[[], dict[str, Any]]
    ) -> dict[str, Any]:
        self.dependencies.quota_policy.preflight(
            (operation,), QuotaBudget(self.dependencies.read_budget_units)
        )
        return action()

    def _ranked(
        self, records: Sequence[Mapping[str, Any]], limit: int
    ) -> tuple[Mapping[str, Any], ...]:
        return self.dependencies.ranker.rank(records, limit)

    def _plan_playlist(
        self, video_ids: list[str], title: str, privacy: str, expires_in_seconds: int
    ) -> dict[str, Any]:
        if not isinstance(video_ids, list) or not 1 <= len(video_ids) <= 50:
            raise DomainError(
                code=ErrorCode.VALIDATION_ERROR,
                message="video_ids must contain between 1 and 50 items.",
                recovery="Provide a bounded ordered list of canonical video IDs.",
                details={"field": "video_ids"},
            )
        ordered_ids = tuple(
            validate_identifier(
                value,
                field="video_ids",
                pattern=re.compile(r"[A-Za-z0-9_-]{1,64}"),
                accepted_format="bounded YouTube video identifiers",
                example="video-alpha",
            )
            for value in video_ids
        )
        normalized_title = validate_text(title, field="title", max_length=200)
        normalized_privacy = validate_enum(
            privacy,
            field="privacy",
            allowed_values=_SUPPORTED_PRIVACY,
            example="private",
        )
        ttl = validate_integer(
            expires_in_seconds,
            field="expires_in_seconds",
            minimum=60,
            maximum=3600,
            example="300",
        )
        now = self.dependencies.now()
        proposal_id = f"proposal-{next(self._proposal_ids):04d}"
        constraints = {"privacy": normalized_privacy, "title": normalized_title}
        canonical = {
            "constraints": constraints,
            "ordered_video_ids": ordered_ids,
            "owner_context": self.dependencies.authenticated_owner.value,
        }
        content_hash = hashlib.sha256(
            json.dumps(canonical, sort_keys=True, separators=(",", ":")).encode("utf-8")
        ).hexdigest()
        proposal = PlaylistProposal(
            proposal_id,
            self.dependencies.authenticated_owner.value,
            constraints,
            ordered_ids,
            0,
            content_hash,
            now,
            now + timedelta(seconds=ttl),
        )
        self.dependencies.store.create_proposal(proposal)  # type: ignore[attr-defined]
        estimate = self.dependencies.quota_policy.preflight(
            (ProviderOperation.PLAYLIST_CREATE,)
            + (ProviderOperation.PLAYLIST_ITEM_INSERT,) * len(ordered_ids),
            QuotaBudget(10_000),
        )
        return {
            "proposal_id": proposal_id,
            "content_hash": content_hash,
            "ordered_video_ids": list(ordered_ids),
            "title": normalized_title,
            "privacy": normalized_privacy,
            "expires_at": proposal.expires_at.isoformat(),
            "estimated_quota_units": estimate.estimated_units,
            "warnings": ["Synthetic offline composition; no Google provider was contacted."],
        }

    def _create_playlist(
        self, proposal_id: str, content_hash: str, confirmed: bool
    ) -> dict[str, Any]:
        normalized_id = validate_text(proposal_id, field="proposal_id", max_length=128)
        normalized_hash = validate_identifier(
            content_hash,
            field="content_hash",
            pattern=re.compile(r"[a-f0-9]{64}"),
            accepted_format="a lowercase SHA-256 content hash",
            example="a" * 64,
        )
        if not isinstance(confirmed, bool):
            raise DomainError(
                ErrorCode.VALIDATION_ERROR,
                "confirmed must be a Boolean.",
                "Set confirmed=true only for the exact current proposal.",
                {"field": "confirmed"},
            )
        proposal = self.dependencies.store.get_proposal(normalized_id)  # type: ignore[attr-defined]
        if proposal is None:
            raise DomainError(
                ErrorCode.PROPOSAL_MISSING,
                "The playlist proposal was not found.",
                "Create a new playlist proposal and confirm it before retrying.",
            )
        provider = (
            self.dependencies.playlist_provider_factory(tuple(proposal.ordered_video_ids))
            if self.dependencies.playlist_provider_factory
            else _default_playlist_provider(tuple(proposal.ordered_video_ids))
        )
        service = PlaylistWriteService(
            self.dependencies.store,  # type: ignore[arg-type]
            provider,
            self.dependencies.quota_policy,
            self.dependencies.now,
            self.dependencies.authenticated_owner,
        )
        result = service.create(
            PlaylistConfirmation(normalized_id, normalized_hash, confirmed),
            QuotaBudget(10_000),
        )
        return {
            "proposal_id": result.proposal_id,
            "playlist_id": result.playlist_id,
            "playlist_url": result.playlist_url,
            "inserted_video_ids": list(result.inserted_video_ids),
            "estimated_quota_units": result.quota.estimated_units,
        }

    def _guarded(
        self,
        action: Callable[[], dict[str, Any]],
        *,
        operation_name: str = "capability",
        correlation_id: str | None = None,
    ) -> dict[str, Any]:
        correlation_id = correlation_id or self.dependencies.correlation_ids()
        try:
            result = action()
            return {"data": result, "correlation_id": correlation_id}
        except DomainError as error:
            raise ToolError(
                json.dumps(_error_view(error, correlation_id), sort_keys=True)
            ) from error
        except ProviderFailure as error:
            mapped = provider_failure_error(
                error.kind, retry_after_seconds=error.retry_after_seconds
            )
            raise ToolError(
                json.dumps(_error_view(mapped, correlation_id), sort_keys=True)
            ) from error
        except Exception as error:
            del error
            raise ToolError(
                json.dumps(
                    {
                        "error": {
                            "code": "internal_error",
                            "message": f"The {operation_name} capability failed safely.",
                            "recovery": "Retry the request or inspect local diagnostics.",
                            "details": {"correlation_id": correlation_id},
                        },
                        "correlation_id": correlation_id,
                    },
                    sort_keys=True,
                )
            ) from None


def build_server(dependencies: MCPDependencies | None = None) -> MCPServer:
    """Return the local stdio/in-memory MCP server composition root."""

    return MCPServerComposition(dependencies or MCPDependencies()).server


def _limit(value: object) -> int:
    return validate_integer(value, field="limit", minimum=1, maximum=50, example="10")


def _channel_operations(
    maximum_candidates: int, upload_sample: int
) -> tuple[ProviderOperation, ...]:
    """Mirror the bounded channel workflow's complete preflight operation set."""

    count = validate_integer(
        maximum_candidates, field="maximum_channel_candidates", minimum=1, maximum=50, example="10"
    )
    sample = validate_integer(
        upload_sample, field="channel_upload_sample", minimum=0, maximum=50, example="3"
    )
    operations: list[ProviderOperation] = [
        ProviderOperation.CHANNEL_METADATA,
        ProviderOperation.CHANNEL_SEARCH,
        ProviderOperation.CHANNEL_METADATA,
    ]
    if sample:
        operations.extend(
            [ProviderOperation.CHANNEL_UPLOADS, ProviderOperation.VIDEO_METADATA] * (1 + count)
        )
    return tuple(operations)


def _proposal_view(proposal: PlaylistProposal) -> dict[str, Any]:
    return {
        "proposal_id": proposal.proposal_id,
        "owner_context": proposal.owner_context,
        "constraints": dict(proposal.constraints),
        "ordered_video_ids": list(proposal.ordered_video_ids),
        "total_duration_seconds": proposal.total_duration_seconds,
        "content_hash": proposal.content_hash,
        "created_at": proposal.created_at.isoformat(),
        "expires_at": proposal.expires_at.isoformat(),
        "status": proposal.status.value,
        "write_outcomes": proposal.write_outcomes,
    }


def _error_view(error: DomainError, correlation_id: str) -> dict[str, Any]:
    return {"error": error.as_dict(), "correlation_id": correlation_id}


def _default_playlist_provider(video_ids: tuple[str, ...]) -> FakePlaylistWriteProvider:
    return FakePlaylistWriteProvider(
        create_outcomes=[
            CreatedPlaylist("synthetic-playlist", "https://example.test/synthetic-playlist")
        ],
        insert_outcomes=[
            CreatedPlaylistItem(f"synthetic-item-{index}") for index, _ in enumerate(video_ids, 1)
        ],
    )
