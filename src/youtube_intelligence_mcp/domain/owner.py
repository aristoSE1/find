"""Opaque owner identity from the trusted credential boundary."""

from dataclasses import dataclass
from re import fullmatch


@dataclass(frozen=True, slots=True)
class AuthenticatedOwnerContext:
    """Local owner reference; never construct from untrusted request data."""

    value: str

    def __post_init__(self) -> None:
        if fullmatch(r"[A-Za-z0-9_-]{1,128}", self.value) is None:
            raise ValueError("value must be an opaque local owner identifier")
