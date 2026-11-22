"""ISO 8601 duration parsing for YouTube content durations."""

from __future__ import annotations

import re

from .errors import DomainError, ErrorCode

# YouTube reports content length as PnDTnHnMnS. Weeks, months and years are
# ambiguous or unused for video lengths, so they are rejected rather than guessed.
# Only ASCII digits are accepted, and the input length is bounded so that integer
# conversion cannot fail on oversized components.
_DURATION = re.compile(r"P(?:([0-9]+)D)?(?:T(?:([0-9]+)H)?(?:([0-9]+)M)?(?:([0-9]+)S)?)?")
_MAX_DURATION_LENGTH = 32


def parse_iso8601_duration(value: object, *, field: str = "duration") -> int:
    """Return whole seconds for a YouTube ISO 8601 duration such as PT4M13S."""

    match = (
        _DURATION.fullmatch(value)
        if isinstance(value, str) and len(value) <= _MAX_DURATION_LENGTH
        else None
    )
    if match is None or not any(match.groups()) or value.endswith("T"):
        raise DomainError(
            ErrorCode.VALIDATION_ERROR,
            f"{field} has an invalid value.",
            f"Provide {field} as an ISO 8601 duration such as PT4M13S.",
            {
                "field": field,
                "accepted_format": "an ISO 8601 duration using days, hours, minutes and seconds",
                "example": "PT4M13S",
            },
        )
    days, hours, minutes, seconds = (int(group or 0) for group in match.groups())
    return ((days * 24 + hours) * 60 + minutes) * 60 + seconds
