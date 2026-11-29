"""Quota-preflighted public video metadata reads for S3-02."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from youtube_intelligence_mcp.domain import DomainError, ErrorCode, VideoReference
from youtube_intelligence_mcp.domain.errors import ProviderFailureKind, provider_failure_error
from youtube_intelligence_mcp.providers import (
    PreflightedReadExecutor,
    ProviderAccess,
    ProviderFailure,
    ProviderOperation,
    ProviderRequest,
    QuotaBudget,
    QuotaEstimate,
)

from .playlist_planning import is_language_tag


def _configuration_error(field: str, example: str) -> DomainError:
    return DomainError(
        ErrorCode.VALIDATION_ERROR,
        f"{field} has an invalid value.",
        f"Provide {field} as {example}.",
        {"field": field, "accepted_format": "a non-negative integer", "example": example},
    )


@dataclass(frozen=True, slots=True)
class VideoMetadataReadConfig:
    """Validated, non-secret configuration for one metadata read."""

    operation_cost: int
    remaining_budget: int

    def __post_init__(self) -> None:
        if isinstance(self.operation_cost, bool) or not isinstance(self.operation_cost, int):
            raise _configuration_error("operation_cost", "1")
        if self.operation_cost < 0:
            raise _configuration_error("operation_cost", "1")
        if isinstance(self.remaining_budget, bool) or not isinstance(self.remaining_budget, int):
            raise _configuration_error("remaining_budget", "100")
        if self.remaining_budget < 0:
            raise _configuration_error("remaining_budget", "100")

    @property
    def budget(self) -> QuotaBudget:
        return QuotaBudget(self.remaining_budget)


@dataclass(frozen=True, slots=True)
class VideoMetadata:
    """Application-owned metadata projection with no raw provider payload."""

    video_id: str
    title: str
    description: str
    tags: tuple[str, ...]
    channel_id: str | None
    channel_title: str | None
    category_id: str | None
    duration_seconds: int | None
    published_at: str | None
    language: str | None = None


@dataclass(frozen=True, slots=True)
class VideoMetadataReadResult:
    """Typed metadata and the quota estimate produced before provider activity."""

    metadata: VideoMetadata
    quota: QuotaEstimate


class VideoMetadataService:
    """Read one canonical public video through an injected preflight executor."""

    def __init__(self, executor: PreflightedReadExecutor, config: VideoMetadataReadConfig) -> None:
        self._executor = executor
        self._config = config
        try:
            configured_cost = executor.configured_cost(ProviderOperation.VIDEO_METADATA)
        except ValueError as error:
            raise _configuration_error(
                "operation_cost", "a configured video metadata cost"
            ) from error
        if configured_cost != config.operation_cost:
            raise DomainError(
                ErrorCode.VALIDATION_ERROR,
                "The configured video metadata quota cost does not match the provider policy.",
                "Use one validated operation_cost for the provider policy and metadata service.",
                {"field": "operation_cost", "example": str(configured_cost)},
            )

    def read(self, reference: VideoReference) -> VideoMetadataReadResult:
        """Fetch and safely project public metadata for one canonical video."""

        canonical_reference = _validate_reference(reference)
        request = ProviderRequest(
            operation=ProviderOperation.VIDEO_METADATA,
            access=ProviderAccess.PUBLIC,
            parameters={"video_id": canonical_reference.video_id},
        )
        try:
            result = self._executor.execute(request, self._config.budget)
        except ProviderFailure as error:
            raise provider_failure_error(
                error.kind, retry_after_seconds=error.retry_after_seconds
            ) from error
        except DomainError:
            raise
        except Exception as error:
            raise DomainError(
                ErrorCode.INTERNAL_ERROR,
                "The video metadata request could not be completed.",
                "Retry the request later.",
            ) from error

        if not result.response.records:
            raise provider_failure_error(ProviderFailureKind.ENTITY_NOT_FOUND)
        try:
            metadata = project_video_metadata(
                canonical_reference.video_id, result.response.records[0]
            )
        except Exception as error:
            raise DomainError(
                ErrorCode.INTERNAL_ERROR,
                "The provider returned invalid video metadata.",
                "Retry the request later or choose another public video.",
            ) from error
        return VideoMetadataReadResult(metadata=metadata, quota=result.quota)


def _validate_reference(reference: object) -> VideoReference:
    """Revalidate the immutable value at this application boundary."""

    if not isinstance(reference, VideoReference):
        VideoReference.parse(object())
    return VideoReference.parse(reference.video_id)


def _text(record: Mapping[str, Any], key: str) -> str:
    value = record.get(key)
    return value.strip() if isinstance(value, str) else ""


def _optional_text(record: Mapping[str, Any], key: str) -> str | None:
    value = _text(record, key)
    return value or None


def _tags(record: Mapping[str, Any]) -> tuple[str, ...]:
    value = record.get("tags")
    if not isinstance(value, (list, tuple)):
        return ()
    return tuple(item.strip() for item in value if isinstance(item, str) and item.strip())


def _duration(record: Mapping[str, Any]) -> int | None:
    value = record.get("duration_seconds")
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        return None
    return value


def project_video_metadata(video_id: str, record: Mapping[str, Any]) -> VideoMetadata:
    """Safely project one validated canonical ID and untrusted provider record."""

    return VideoMetadata(
        video_id=video_id,
        title=_text(record, "title"),
        description=_text(record, "description"),
        tags=_tags(record),
        channel_id=_optional_text(record, "channel_id"),
        channel_title=_optional_text(record, "channel_title"),
        category_id=_optional_text(record, "category_id"),
        duration_seconds=_duration(record),
        published_at=_optional_text(record, "published_at"),
        language=(
            record["default_audio_language"].strip().casefold()
            if isinstance(record.get("default_audio_language"), str)
            and is_language_tag(record["default_audio_language"].strip())
            else None
        ),
    )
