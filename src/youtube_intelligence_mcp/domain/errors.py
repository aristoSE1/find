"""Provider-independent domain errors and safe error payloads."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum
from typing import Any


class ErrorCode(StrEnum):
    """Stable error codes exposed by the product contract."""

    VALIDATION_ERROR = "validation_error"
    NOT_FOUND = "not_found"
    UNAVAILABLE = "unavailable"
    AUTHORIZATION_REQUIRED = "authorization_required"
    PERMISSION_DENIED = "permission_denied"
    YOUTUBE_SIGNUP_REQUIRED = "youtube_signup_required"
    QUOTA_EXCEEDED = "quota_exceeded"
    RATE_LIMITED = "rate_limited"
    PROPOSAL_MISSING = "proposal_missing"
    PROPOSAL_EXPIRED = "proposal_expired"
    PROPOSAL_CONSUMED = "proposal_consumed"
    CONFIRMATION_MISMATCH = "confirmation_mismatch"
    PARTIAL_WRITE = "partial_write"
    INTERNAL_ERROR = "internal_error"


class ProviderFailureKind(StrEnum):
    """Provider outcomes that need stable product-level mapping."""

    ENTITY_NOT_FOUND = "entity_not_found"
    ENTITY_UNAVAILABLE = "entity_unavailable"
    QUOTA_EXCEEDED = "quota_exceeded"
    RATE_LIMITED = "rate_limited"
    TRANSIENT_FAILURE = "transient_failure"
    TOKEN_EXPIRED = "token_expired"
    PERMISSION_DENIED = "permission_denied"
    YOUTUBE_SIGNUP_REQUIRED = "youtube_signup_required"


SENSITIVE_KEY_PARTS = (
    "token",
    "secret",
    "credential",
    "authorization",
    "private_key",
    "password",
)


def _is_sensitive_key(key: str) -> bool:
    normalized = key.casefold().replace("-", "_")
    return any(part in normalized for part in SENSITIVE_KEY_PARTS)


def redact_details(value: Any) -> Any:
    """Return detail values without credential material or provider payloads."""

    if isinstance(value, Mapping):
        return {
            str(key): "[redacted]" if _is_sensitive_key(str(key)) else redact_details(item)
            for key, item in value.items()
        }
    if isinstance(value, tuple):
        return tuple(redact_details(item) for item in value)
    if isinstance(value, list):
        return [redact_details(item) for item in value]
    return value


@dataclass(frozen=True)
class ErrorPayload:
    """Structured, user-safe form of a domain error."""

    code: ErrorCode
    message: str
    recovery: str
    details: Mapping[str, Any]

    def as_dict(self) -> dict[str, Any]:
        return {
            "code": self.code.value,
            "message": self.message,
            "recovery": self.recovery,
            "details": dict(self.details),
        }


class DomainError(Exception):
    """A predictable failure that the transport can safely expose."""

    def __init__(
        self,
        code: ErrorCode,
        message: str,
        recovery: str,
        details: Mapping[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.payload = ErrorPayload(
            code=code,
            message=message,
            recovery=recovery,
            details=redact_details(details or {}),
        )

    @property
    def code(self) -> ErrorCode:
        return self.payload.code

    def as_dict(self) -> dict[str, Any]:
        return self.payload.as_dict()


def provider_failure_error(
    kind: ProviderFailureKind,
    *,
    retry_after_seconds: float | None = None,
) -> DomainError:
    """Map a normalized provider failure to a stable, safe domain error."""

    if kind is ProviderFailureKind.ENTITY_NOT_FOUND:
        return DomainError(
            ErrorCode.NOT_FOUND,
            "The requested YouTube entity was not found.",
            "Check the identifier or URL and try again.",
        )
    if kind is ProviderFailureKind.ENTITY_UNAVAILABLE:
        return DomainError(
            ErrorCode.UNAVAILABLE,
            "The requested YouTube entity is unavailable.",
            "Choose another public entity and try again.",
        )
    if kind is ProviderFailureKind.QUOTA_EXCEEDED:
        return DomainError(
            ErrorCode.QUOTA_EXCEEDED,
            "The request exceeds the configured quota budget.",
            "Use a narrower request or retry after the quota budget is available.",
        )
    if kind is ProviderFailureKind.RATE_LIMITED:
        details = {"retry_after_seconds": retry_after_seconds} if retry_after_seconds else {}
        return DomainError(
            ErrorCode.RATE_LIMITED,
            "The provider is rate limiting requests.",
            "Wait before retrying the same request.",
            details,
        )
    if kind is ProviderFailureKind.TRANSIENT_FAILURE:
        return DomainError(
            ErrorCode.UNAVAILABLE,
            "The provider is temporarily unavailable.",
            "Wait before retrying the same request.",
        )
    if kind is ProviderFailureKind.TOKEN_EXPIRED:
        return DomainError(
            ErrorCode.AUTHORIZATION_REQUIRED,
            "The current authorization has expired.",
            "Sign in again to renew authorization.",
        )
    if kind is ProviderFailureKind.PERMISSION_DENIED:
        return DomainError(
            ErrorCode.PERMISSION_DENIED,
            "The current authorization does not permit this action.",
            "Grant the required scope or choose a permitted action.",
        )
    if kind is ProviderFailureKind.YOUTUBE_SIGNUP_REQUIRED:
        return DomainError(
            ErrorCode.YOUTUBE_SIGNUP_REQUIRED,
            "The authorized Google account needs a YouTube channel before it can create playlists.",
            "Create or enable a YouTube channel for the authorized account, then try again.",
        )
    raise ValueError(f"Unsupported provider failure kind: {kind}")
