"""Calendar dates from optional provider metadata."""

from datetime import UTC, date, datetime


def metadata_calendar_date(value: object) -> date | None:
    """Parse a calendar date or an offset timestamp normalized to UTC."""
    if not isinstance(value, str):
        return None
    value = value.strip()
    try:
        if len(value) == 10:
            parsed = date.fromisoformat(value)
            return parsed if parsed.isoformat() == value else None
        if "T" in value:
            timestamp = datetime.fromisoformat(value)
            if timestamp.tzinfo is not None:
                return timestamp.astimezone(UTC).date()
    except (ValueError, OverflowError):
        # Invalid provider data, including timestamps outside the UTC date range.
        return None
    return None
