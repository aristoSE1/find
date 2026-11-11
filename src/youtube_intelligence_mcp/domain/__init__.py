"""Provider-independent domain models, contracts, and policies."""

from .contracts import DateRange, PageRequest, ResultEnvelope
from .errors import (
    DomainError,
    ErrorCode,
    ErrorPayload,
    ProviderFailureKind,
    provider_failure_error,
)

__all__ = [
    "DateRange",
    "DomainError",
    "ErrorCode",
    "ErrorPayload",
    "PageRequest",
    "ProviderFailureKind",
    "ResultEnvelope",
    "provider_failure_error",
]

