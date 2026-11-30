"""Single-use local OAuth callback listener with no request logging."""

from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlsplit


class CallbackFailure(Exception):
    """Safe callback failure without request data."""


class LoopbackListener:
    """Bind loopback before authorization and accept one bounded callback."""

    def __init__(self, timeout: float = 120) -> None:
        self._callback = None
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                parsed = urlsplit(self.path)
                values = parse_qs(parsed.query, keep_blank_values=True)
                if (
                    parsed.path == "/oauth/callback"
                    and {"state", "code"}.issubset(values)
                    and set(values).issubset({"state", "code", "scope", "authuser", "prompt"})
                    and all(len(values[k]) == 1 and values[k][0] for k in values)
                ):
                    outer._callback = (values["state"][0], values["code"][0])
                else:
                    outer._callback = False
                body = b"Return to the application."
                self.send_response(200 if outer._callback else 400)
                self.send_header("Content-Type", "text/plain; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, format, *args):
                pass

        self._server = HTTPServer(("127.0.0.1", 0), Handler)
        self._server.timeout = timeout

    @property
    def port(self) -> int:
        return self._server.server_port

    def receive(self) -> tuple[str, str]:
        try:
            self._server.handle_request()
            if not isinstance(self._callback, tuple):
                raise CallbackFailure("Authorization callback was not completed.")
            return self._callback
        finally:
            self._server.server_close()

    def close(self) -> None:
        self._server.server_close()
