"""Deterministic provider fake for offline integration tests."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field

from .contracts import ProviderFailure, ProviderRequest, ProviderResponse
from .playlist import (
    CreatedPlaylist,
    CreatedPlaylistItem,
    CreatePlaylistCommand,
    InsertPlaylistItemCommand,
)


@dataclass
class FakeYouTubeProvider:
    """Records requests and returns scripted normalized responses or failures."""

    scripted_outcomes: list[ProviderResponse | ProviderFailure] = field(default_factory=list)
    calls: list[ProviderRequest] = field(default_factory=list)
    default_response: ProviderResponse | Callable[[ProviderRequest], ProviderResponse] = field(
        default_factory=lambda: ProviderResponse(records=())
    )

    def execute_read(self, request: ProviderRequest) -> ProviderResponse:
        self.calls.append(request)
        if not self.scripted_outcomes:
            if callable(self.default_response):
                return self.default_response(request)
            return self.default_response
        outcome = self.scripted_outcomes.pop(0)
        if isinstance(outcome, ProviderFailure):
            raise outcome
        return outcome


@dataclass
class FakePlaylistWriteProvider:
    """Offline write fake that records commands without contacting YouTube."""

    create_outcomes: list[CreatedPlaylist | ProviderFailure] = field(default_factory=list)
    insert_outcomes: list[CreatedPlaylistItem | ProviderFailure] = field(default_factory=list)
    create_calls: list[CreatePlaylistCommand] = field(default_factory=list)
    insert_calls: list[InsertPlaylistItemCommand] = field(default_factory=list)

    def create_playlist(self, command: CreatePlaylistCommand) -> CreatedPlaylist:
        self.create_calls.append(command)
        if not self.create_outcomes:
            raise AssertionError("No scripted playlist-create outcome")
        outcome = self.create_outcomes.pop(0)
        if isinstance(outcome, ProviderFailure):
            raise outcome
        return outcome

    def insert_playlist_item(self, command: InsertPlaylistItemCommand) -> CreatedPlaylistItem:
        self.insert_calls.append(command)
        if not self.insert_outcomes:
            raise AssertionError("No scripted playlist-item outcome")
        outcome = self.insert_outcomes.pop(0)
        if isinstance(outcome, ProviderFailure):
            raise outcome
        return outcome
