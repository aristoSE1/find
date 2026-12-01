"""Single-use local OAuth callback listener with no request logging."""

import socket
import threading
import time
from contextlib import suppress
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlsplit


class CallbackFailure(Exception):
    """Safe callback failure without request data."""


class LoopbackListener:
    """Bind loopback before authorization and accept one bounded callback."""

    def __init__(self, timeout: float = 120) -> None:
        if (
            isinstance(timeout, bool)
            or not isinstance(timeout, (int, float))
            or not 0 < timeout <= 600
        ):
            raise ValueError("Invalid callback timeout.")
        self._callback = None
        self._timeout = timeout
        self._socket_lock = threading.Lock()
        self._accepted = None
        self._closed = False
        self._started = False
        self._done = threading.Event()
        outer = self

        class Server(HTTPServer):
            def handle_error(self, request, client_address):
                # Callback contents and socket errors must never reach logs.
                pass

            def get_request(self):
                connection, address = super().get_request()
                with outer._socket_lock:
                    if outer._closed:
                        connection.close()
                        raise OSError("Listener closed")
                    outer._accepted = connection
                return connection, address

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                parsed = urlsplit(self.path)
                values = parse_qs(parsed.query, keep_blank_values=True)
                if (
                    parsed.path == "/oauth/callback"
                    and {"state", "code", "iss"}.issubset(values)
                    and set(values).issubset(
                        {"state", "code", "iss", "scope", "authuser", "prompt"}
                    )
                    and all(len(values[k]) == 1 and values[k][0] for k in values)
                    and values["iss"][0] == "https://accounts.google.com"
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

        self._server = Server(("127.0.0.1", 0), Handler)
        self._server.timeout = timeout

    @property
    def port(self) -> int:
        return self._server.server_port

    def receive(self) -> tuple[str, str]:
        with self._socket_lock:
            if self._started or self._closed:
                raise CallbackFailure("Authorization callback was not completed.")
            self._started = True

        def handle():
            try:
                deadline = time.monotonic() + self._timeout
                while not self._closed and not isinstance(self._callback, tuple):
                    remaining = deadline - time.monotonic()
                    if remaining <= 0:
                        break
                    self._server.timeout = remaining
                    try:
                        self._server.handle_request()
                    except OSError:
                        break
            finally:
                self._done.set()

        thread = threading.Thread(target=handle, daemon=True)
        thread.start()
        try:
            if not self._done.wait(self._timeout) or self._closed:
                raise CallbackFailure("Authorization callback was not completed.")
            if not isinstance(self._callback, tuple):
                raise CallbackFailure("Authorization callback was not completed.")
            return self._callback
        finally:
            self.close()
            thread.join(1)

    def close(self) -> None:
        with self._socket_lock:
            self._closed = True
            self._done.set()
            if self._accepted is not None:
                with suppress(OSError):
                    self._accepted.shutdown(socket.SHUT_RDWR)
                with suppress(OSError):
                    self._accepted.close()
            self._server.server_close()
