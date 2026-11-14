"""Deterministic provider fake for offline integration tests."""

from __future__ import annotations

from dataclasses import dataclass, field

from .contracts import ProviderFailure, ProviderRequest, ProviderResponse


@dataclass
class FakeYouTubeProvider:
    """Records requests and returns scripted normalized responses or failures."""

    scripted_outcomes: list[ProviderResponse | ProviderFailure] = field(default_factory=list)
    calls: list[ProviderRequest] = field(default_factory=list)
    default_response: ProviderResponse = field(default_factory=lambda: ProviderResponse(records=()))

    def execute_read(self, request: ProviderRequest) -> ProviderResponse:
        self.calls.append(request)
        if not self.scripted_outcomes:
            return self.default_response
        outcome = self.scripted_outcomes.pop(0)
        if isinstance(outcome, ProviderFailure):
            raise outcome
        return outcome
