"""ISO 8601 duration parsing for YouTube content durations."""

from __future__ import annotations

import re

from .errors import DomainError, ErrorCode

# YouTube reports content length as PnDTnHnMnS. Weeks, months and years are
# ambiguous or unused for video lengths, so they are rejected rather than guessed.
_DURATION = re.compile(r"P(?:(\d+)D)?(?:T(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?)?")


def parse_iso8601_duration(value: object, *, field: str = "duration") -> int:
    """Return whole seconds for a YouTube ISO 8601 duration such as PT4M13S."""

    match = _DURATION.fullmatch(value) if isinstance(value, str) else None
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
