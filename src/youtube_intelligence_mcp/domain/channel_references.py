"""Public YouTube channel references accepted by FR-2."""

import re
import unicodedata
from urllib.parse import unquote

from .errors import DomainError, ErrorCode

CHANNEL_ID = re.compile(r"UC[A-Za-z0-9_-]{22}")
_URL = re.compile(r"https://(?:www\.|m\.)?youtube\.com/([^?#]+?)/?(?:[?#].*)?", re.I)


def channel_reference(value: str) -> tuple[str, str]:
    """Return the channels.list filter and normalized reference."""
    value = value.strip()
    match = _URL.fullmatch(value)
    if match:
        path = unquote(match[1])
        if path.startswith("channel/") and CHANNEL_ID.fullmatch(path[8:]):
            return "id", path[8:]
        value = path if path.startswith("@") else ""
    elif CHANNEL_ID.fullmatch(value):
        return "id", value
    handle = value[1:]
    if (
        value.startswith("@")
        and 1 <= len(handle) <= 30
        and all(c in "_.-·" or unicodedata.category(c)[0] in "LMN" for c in handle)
        and handle[0] not in "_.-·"
        and handle[-1] not in "_.-·"
    ):
        return "forHandle", value
    raise DomainError(
        ErrorCode.VALIDATION_ERROR,
        "Invalid channel reference.",
        "Provide a channel ID, @handle, or HTTPS YouTube channel URL.",
    )
