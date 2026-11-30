"""Single-writer composition of one owner-bound authorized session."""

from dataclasses import dataclass

from .single_writer import SingleWriter, user_runtime_lock_path


@dataclass(frozen=True)
class AuthorizedComponents:
    credentials: object
    owner: object
    provider: object
    write_provider: object


class CredentialRuntime:
    """Keep the cross-process lock for the entire lifetime of a session."""

    def __init__(self, adapter, transport, provider_factory, router_factory) -> None:
        self._guard = SingleWriter(user_runtime_lock_path())
        self._adapter = adapter
        self._transport = transport
        self._provider_factory = provider_factory
        self._router_factory = router_factory
        self._closed = False
        self._session = None
        self._restored = False

    def context(self, session) -> AuthorizedComponents:
        """Resolve local components without performing provider or OAuth HTTP."""
        if self._closed:
            raise RuntimeError("Credential runtime is closed.")
        owner, request = self._adapter.bind_request(session, self._transport)
        writer = self._provider_factory(request, owner.value)
        reader = self._router_factory(writer)
        return AuthorizedComponents(self._adapter, owner, reader, writer)

    def restore_context(self) -> AuthorizedComponents | None:
        """Restore local state only; no OAuth or YouTube HTTP is performed."""
        if self._closed:
            raise RuntimeError("Credential runtime is closed.")
        if not self._restored:
            self._session = self._adapter.restore()
            self._restored = True
        return None if self._session is None else self.context(self._session)

    def authorize(self, capability, open_browser):
        """Explicitly start local consent; no credentials or callback URL are printed."""
        if self._closed:
            raise RuntimeError("Credential runtime is closed.")
        listener, pending, url = self._adapter.start_loopback(capability)
        try:
            if not open_browser(url):
                raise RuntimeError("Browser could not be opened.")
            state, code = listener.receive()
            self._session = self._adapter.finish(pending, state, code)
            self._restored = True
            return self.context(self._session)
        finally:
            listener.close()

    def close(self) -> None:
        if not self._closed:
            self._adapter.close()
            self._guard.close()
            self._closed = True
