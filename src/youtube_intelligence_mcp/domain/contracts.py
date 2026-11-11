"""Validated shared command and result contracts for MCP handlers."""

from __future__ import annotations

from collections.abc import Collection, Mapping
from dataclasses import dataclass
from datetime import date
from re import Pattern
from typing import Any
from urllib.parse import urlparse

from .errors import DomainError, ErrorCode


def _validation_error(
    field: str,
    accepted_format: str,
    example: str,
) -> DomainError:
    return DomainError(
        ErrorCode.VALIDATION_ERROR,
        f"{field} has an invalid value.",
        f"Provide {field} as {example}.",
        {
            "field": field,
            "accepted_format": accepted_format,
            "example": example,
        },
    )


def validate_text(
    value: object,
    *,
    field: str,
    min_length: int = 1,
    max_length: int = 4096,
    example: str = "non-empty text",
) -> str:
    """Validate a bounded non-empty text value and return its trimmed form."""

    if not isinstance(value, str):
        raise _validation_error(field, "text", example)
    normalized = value.strip()
    if not min_length <= len(normalized) <= max_length:
        accepted = f"text between {min_length} and {max_length} characters"
        raise _validation_error(field, accepted, example)
    return normalized


def validate_identifier(
    value: object,
    *,
    field: str,
    pattern: Pattern[str],
    accepted_format: str,
    example: str,
) -> str:
    """Validate a canonical identifier against a caller-owned schema pattern."""

    identifier = validate_text(value, field=field, example=example)
    if not pattern.fullmatch(identifier):
        raise _validation_error(field, accepted_format, example)
    return identifier


def validate_https_url(
    value: object,
    *,
    field: str,
    allowed_hosts: Collection[str],
    example: str,
) -> str:
    """Validate a HTTPS URL against an explicit host allowlist."""

    url = validate_text(value, field=field, max_length=2048, example=example)
    parsed = urlparse(url)
    allowed = {host.casefold() for host in allowed_hosts}
    if (
        parsed.scheme != "https"
        or not parsed.hostname
        or parsed.hostname.casefold() not in allowed
        or parsed.username is not None
        or parsed.password is not None
    ):
        raise _validation_error(field, "an HTTPS URL for an allowed host", example)
    return url


def validate_enum(
    value: object,
    *,
    field: str,
    allowed_values: Collection[str],
    example: str,
) -> str:
    """Validate an exact, case-sensitive value from an explicit enumeration."""

    if not isinstance(value, str) or value not in allowed_values:
        accepted = f"one of {', '.join(sorted(allowed_values))}"
        raise _validation_error(field, accepted, example)
    return value


def validate_integer(
    value: object,
    *,
    field: str,
    minimum: int,
    maximum: int,
    example: str,
) -> int:
    """Validate a bounded integer without accepting booleans as integers."""

    if isinstance(value, bool) or not isinstance(value, int) or not minimum <= value <= maximum:
        accepted = f"an integer from {minimum} to {maximum}"
        raise _validation_error(field, accepted, example)
    return value


def validate_iso_date(value: object, *, field: str, example: str) -> date:
    """Validate a calendar date represented in ISO 8601 format."""

    if not isinstance(value, str):
        raise _validation_error(field, "an ISO 8601 date", example)
    try:
        return date.fromisoformat(value)
    except ValueError as error:
        raise _validation_error(field, "an ISO 8601 date", example) from error


@dataclass(frozen=True)
class DateRange:
    """An inclusive date range with validated chronological order."""

    start: date
    end: date

    @classmethod
    def from_values(cls, start: object, end: object) -> DateRange:
        start_date = validate_iso_date(start, field="start_date", example="2026-01-01")
        end_date = validate_iso_date(end, field="end_date", example="2026-01-31")
        if start_date > end_date:
            raise DomainError(
                ErrorCode.VALIDATION_ERROR,
                "start_date must be on or before end_date.",
                "Choose a start_date that is on or before end_date.",
                {
                    "field": "start_date",
                    "accepted_format": "a date on or before end_date",
                    "example": "start_date=2026-01-01 and end_date=2026-01-31",
                },
            )
        return cls(start=start_date, end=end_date)


@dataclass(frozen=True)
class PageRequest:
    """A validated bounded request used by read-only tool contracts."""

    limit: int
    date_range: DateRange | None = None

    @classmethod
    def from_values(
        cls,
        *,
        limit: object = 10,
        start_date: object | None = None,
        end_date: object | None = None,
    ) -> PageRequest:
        validated_limit = validate_integer(
            limit,
            field="limit",
            minimum=1,
            maximum=50,
            example="10",
        )
        if (start_date is None) != (end_date is None):
            raise DomainError(
                ErrorCode.VALIDATION_ERROR,
                "start_date and end_date must be provided together.",
                "Provide both start_date and end_date, or omit both.",
                {
                    "field": "date_range",
                    "accepted_format": "both start_date and end_date as ISO 8601 dates",
                    "example": "start_date=2026-01-01 and end_date=2026-01-31",
                },
            )
        date_range = DateRange.from_values(start_date, end_date) if start_date is not None else None
        return cls(limit=validated_limit, date_range=date_range)


@dataclass(frozen=True)
class ResultEnvelope:
    """Transport-neutral structured result returned by an application service."""

    data: Mapping[str, Any]
    correlation_id: str
    diagnostics: Mapping[str, Any]

    def as_dict(self) -> dict[str, Any]:
        return {
            "data": dict(self.data),
            "correlation_id": self.correlation_id,
            "diagnostics": dict(self.diagnostics),
        }
