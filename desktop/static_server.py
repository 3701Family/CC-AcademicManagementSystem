"""Loopback static asset server with runtime config injection for pywebview."""

from __future__ import annotations

import json
import mimetypes
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Callable, Mapping
from urllib.parse import unquote, urlsplit

_MIME_TYPES = {
    ".html": "text/html; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".mjs": "text/javascript; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".json": "application/json; charset=utf-8",
    ".svg": "image/svg+xml",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".gif": "image/gif",
    ".ico": "image/x-icon",
    ".woff": "font/woff",
    ".woff2": "font/woff2",
    ".map": "application/json; charset=utf-8",
}


class LocalStaticServer:
    """Serve only our frontend directory on 127.0.0.1 with an ephemeral port."""

    def __init__(self, frontend_dir: Path, config_provider: Callable[[], Mapping[str, Any]]) -> None:
        self.frontend_dir = Path(frontend_dir).resolve()
        self.config_provider = config_provider
        self._server: ThreadingHTTPServer | None = None
        self._thread: threading.Thread | None = None
        self.url = ""

    def start(self) -> str:
        frontend_dir = self.frontend_dir
        config_provider = self.config_provider

        class Handler(BaseHTTPRequestHandler):
            server_version = "AcademicDesktop/1.0"

            def log_message(self, format: str, *args: Any) -> None:  # noqa: A003
                return

            def do_GET(self) -> None:  # noqa: N802
                self._serve(send_body=True)

            def do_HEAD(self) -> None:  # noqa: N802
                self._serve(send_body=False)

            def _send(self, status: int, content_type: str, body: bytes, send_body: bool, *, no_store: bool = False) -> None:
                self.send_response(status)
                self.send_header("Content-Type", content_type)
                self.send_header("Content-Length", str(len(body)))
                self.send_header("X-Content-Type-Options", "nosniff")
                self.send_header("Referrer-Policy", "no-referrer")
                if no_store:
                    self.send_header("Cache-Control", "no-store")
                self.end_headers()
                if send_body:
                    try:
                        self.wfile.write(body)
                    except (BrokenPipeError, ConnectionAbortedError, ConnectionResetError):
                        pass

            def _serve(self, *, send_body: bool) -> None:
                path = unquote(urlsplit(self.path).path)
                if path == "/__desktop_ping":
                    self._send(200, "application/json; charset=utf-8", b'{"ok":true}', send_body, no_store=True)
                    return
                # index.html loads ``js/config.js``; keep the legacy root alias
                # as well so both browser-dev and desktop injections work.
                if path in {"/config.js", "/js/config.js"}:
                    payload = json.dumps(config_provider(), ensure_ascii=False)
                    body = f"window.__ACADEMIC_CONFIG__ = {payload};\n".encode("utf-8")
                    self._send(200, "text/javascript; charset=utf-8", body, send_body, no_store=True)
                    return
                relative = "index.html" if path in {"", "/"} else path.lstrip("/")
                candidate = (frontend_dir / relative).resolve()
                try:
                    candidate.relative_to(frontend_dir)
                except ValueError:
                    self._send(403, "text/plain; charset=utf-8", b"Forbidden", send_body)
                    return
                if not candidate.is_file():
                    self._send(404, "text/plain; charset=utf-8", b"Not Found", send_body)
                    return
                content_type = _MIME_TYPES.get(candidate.suffix.lower()) or mimetypes.guess_type(candidate.name)[0] or "application/octet-stream"
                try:
                    body = candidate.read_bytes()
                except OSError:
                    self._send(404, "text/plain; charset=utf-8", b"Not Found", send_body)
                    return
                self._send(200, content_type, body, send_body)

        self._server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self._server.daemon_threads = True
        host, port = self._server.server_address[:2]
        self.url = f"http://{host}:{port}"
        self._thread = threading.Thread(target=self._server.serve_forever, kwargs={"poll_interval": 0.2}, name="academic-static", daemon=True)
        self._thread.start()
        return self.url

    def stop(self) -> None:
        server = self._server
        self._server = None
        if server is not None:
            try:
                server.shutdown()
            finally:
                server.server_close()
        if self._thread is not None:
            self._thread.join(timeout=3)
            self._thread = None
