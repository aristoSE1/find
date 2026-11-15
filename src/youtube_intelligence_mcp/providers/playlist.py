"""Normalized playlist-write contracts for the future official provider adapter."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class CreatePlaylistCommand:
    """Validated playlist fields that can safely reach the provider adapter."""

    owner_context: str
    title: str
    privacy: str


@dataclass(frozen=True)
class InsertPlaylistItemCommand:
    """One validated proposed item, kept separate from provider response metadata."""

    owner_context: str
    playlist_id: str
    video_id: str


@dataclass(frozen=True)
class CreatedPlaylist:
    """Normalized outcome of a successful playlist creation."""

    playlist_id: str
    playlist_url: str


@dataclass(frozen=True)
class CreatedPlaylistItem:
    """Normalized outcome of inserting one proposed video."""

    playlist_item_id: str


class PlaylistWriteProvider(Protocol):
    """Write boundary with no retry or raw provider-payload surface."""

    def create_playlist(self, command: CreatePlaylistCommand) -> CreatedPlaylist:
        """Create a playlist once the service has consumed a proposal."""

    def insert_playlist_item(self, command: InsertPlaylistItemCommand) -> CreatedPlaylistItem:
        """Insert exactly one proposed video in the supplied order."""
