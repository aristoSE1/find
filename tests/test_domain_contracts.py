"""Deterministic tests for shared domain contracts."""

from __future__ import annotations

import re
from datetime import date

import pytest

from youtube_intelligence_mcp.domain.contracts import (
    DateRange,
    PageRequest,
    validate_enum,
    validate_https_url,
    validate_identifier,
    validate_integer,
    validate_text,
)
from youtube_intelligence_mcp.domain.errors import (
    DomainError,
    ErrorCode,
    ProviderFailureKind,
    provider_failure_error,
)


def test_validators_return_normalized_values() -> None:
    assert validate_text("  topic  ", field="topic") == "topic"
    assert validate_identifier(
        "AbCdEf12345",
        field="video_id",
        pattern=re.compile(r"[A-Za-z0-9_-]{11}"),
        accepted_format="an 11-character video ID",
        example="dQw4w9WgXcQ",
    ) == "AbCdEf12345"
    assert validate_https_url(
        "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
        field="video_url",
        allowed_hosts={"www.youtube.com", "youtu.be"},
        example="https://www.youtube.com/watch?v=dQw4w9WgXcQ",
    ).startswith("https://")
    assert (
        validate_enum(
            "private",
            field="privacy",
            allowed_values={"private", "unlisted"},
            example="private",
        )
        == "private"
    )
    assert validate_integer(5, field="limit", minimum=1, maximum=50, example="10") == 5


@pytest.mark.parametrize(
    ("validator", "value"),
    [
        (lambda value: validate_text(value, field="topic"), " "),
        (
            lambda value: validate_identifier(
                value,
                field="video_id",
                pattern=re.compile(r"[A-Za-z0-9_-]{11}"),
                accepted_format="an 11-character video ID",
                example="dQw4w9WgXcQ",
            ),
            "short",
        ),
        (
            lambda value: validate_https_url(
                value,
                field="video_url",
                allowed_hosts={"www.youtube.com"},
                example="https://www.youtube.com/watch?v=dQw4w9WgXcQ",
            ),
            "http://www.youtube.com/watch?v=dQw4w9WgXcQ",
        ),
        (
            lambda value: validate_https_url(
                value,
                field="video_url",
                allowed_hosts={"www.youtube.com"},
                example="https://www.youtube.com/watch?v=dQw4w9WgXcQ",
            ),
            "https://user:password@www.youtube.com/watch?v=dQw4w9WgXcQ",
        ),
        (
            lambda value: validate_enum(
                value,
                field="privacy",
                allowed_values={"private"},
                example="private",
            ),
            "public",
        ),
        (
            lambda value: validate_integer(
                value,
                field="limit",
                minimum=1,
                maximum=50,
                example="10",
            ),
            True,
        ),
    ],
)
def test_invalid_inputs_have_safe_validation_payloads(validator: object, value: object) -> None:
    with pytest.raises(DomainError) as captured:
        validator(value)  # type: ignore[operator]

    payload = captured.value.as_dict()
    assert payload["code"] == ErrorCode.VALIDATION_ERROR
    assert payload["message"]
    assert payload["recovery"]
    assert {"field", "accepted_format", "example"}.issubset(payload["details"])


def test_date_range_rejects_reversed_dates() -> None:
    with pytest.raises(DomainError) as captured:
        DateRange.from_values("2026-02-01", "2026-01-01")

    assert captured.value.code is ErrorCode.VALIDATION_ERROR
    assert captured.value.as_dict()["details"]["field"] == "start_date"


def test_page_request_validates_paired_date_range() -> None:
    page = PageRequest.from_values(limit=25, start_date="2026-01-01", end_date="2026-01-31")

    assert page.limit == 25
    assert page.date_range == DateRange(date(2026, 1, 1), date(2026, 1, 31))

    with pytest.raises(DomainError) as captured:
        PageRequest.from_values(start_date="2026-01-01")

    assert captured.value.code is ErrorCode.VALIDATION_ERROR


@pytest.mark.parametrize(
    ("kind", "code"),
    [
        (ProviderFailureKind.ENTITY_NOT_FOUND, ErrorCode.NOT_FOUND),
        (ProviderFailureKind.ENTITY_UNAVAILABLE, ErrorCode.UNAVAILABLE),
        (ProviderFailureKind.QUOTA_EXCEEDED, ErrorCode.QUOTA_EXCEEDED),
        (ProviderFailureKind.RATE_LIMITED, ErrorCode.RATE_LIMITED),
        (ProviderFailureKind.TOKEN_EXPIRED, ErrorCode.AUTHORIZATION_REQUIRED),
        (ProviderFailureKind.PERMISSION_DENIED, ErrorCode.PERMISSION_DENIED),
        (ProviderFailureKind.YOUTUBE_SIGNUP_REQUIRED, ErrorCode.YOUTUBE_SIGNUP_REQUIRED),
    ],
)
def test_provider_failures_map_to_stable_domain_codes(
    kind: ProviderFailureKind,
    code: ErrorCode,
) -> None:
    error = provider_failure_error(kind, retry_after_seconds=30)

    assert error.code is code
    assert error.as_dict()["message"]
    assert error.as_dict()["recovery"]


def test_error_details_redact_sensitive_values() -> None:
    error = DomainError(
        ErrorCode.INTERNAL_ERROR,
        "The operation could not be completed.",
        "Retry the request later.",
        {"access_token": "secret", "nested": {"refresh_token": "secret"}, "field": "topic"},
    )

    assert error.as_dict()["details"] == {
        "access_token": "[redacted]",
        "nested": {"refresh_token": "[redacted]"},
        "field": "topic",
    }
