"""Provider-independent domain models, contracts, and policies."""

from .clock import Clock
from .contracts import DateRange, PageRequest, ResultEnvelope
from .errors import (
    DomainError,
    ErrorCode,
    ErrorPayload,
    ProviderFailureKind,
    provider_failure_error,
)
from .video_references import VideoReference, parse_video_reference

__all__ = [
    "DateRange",
    "Clock",
    "DomainError",
    "ErrorCode",
    "ErrorPayload",
    "PageRequest",
    "ProviderFailureKind",
    "ResultEnvelope",
    "VideoReference",
    "parse_video_reference",
    "provider_failure_error",
]

