"""Single-writer composition of one owner-bound authorized session."""

from dataclasses import dataclass
from pathlib import Path

from .single_writer import SingleWriter


@dataclass(frozen=True)
class AuthorizedComponents:
    credentials: object
    owner: object
    provider: object
    write_provider: object


class CredentialRuntime:
    """Keep the cross-process lock for the entire lifetime of a session."""

    def __init__(
        self, lock_path: Path, adapter, transport, provider_factory, router_factory
    ) -> None:
        self._guard = SingleWriter(lock_path)
        self._adapter = adapter
        self._transport = transport
        self._provider_factory = provider_factory
        self._router_factory = router_factory
        self._closed = False

    def context(self, session) -> AuthorizedComponents:
        """Resolve local components without performing provider or OAuth HTTP."""
        if self._closed:
            raise RuntimeError("Credential runtime is closed.")
        owner, request = self._adapter.bind_request(session, self._transport)
        writer = self._provider_factory(request, owner.value)
        reader = self._router_factory(writer)
        return AuthorizedComponents(self._adapter, owner, reader, writer)

    def close(self) -> None:
        if not self._closed:
            self._adapter.close()
            self._guard.close()
            self._closed = True
