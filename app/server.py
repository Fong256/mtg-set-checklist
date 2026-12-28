"""Tiny localhost-only static server for the UI and set-symbol icons."""

from __future__ import annotations

import logging
import re
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlsplit

log = logging.getLogger(__name__)

ICON_ROUTE_RE = re.compile(r"^/icons/set_([a-z0-9][a-z0-9_-]{0,23})\.svg$")

FALLBACK_ICON = (
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24">'
    '<path fill="#000" fill-rule="evenodd" '
    'd="M12 1.1 21.6 6.5v11L12 22.9 2.4 17.5v-11L12 1.1Zm0 3.6L5.9 8.3v7.4l6.1 3.4 6.1-3.4V8.3L12 4.7Z"/>'
    '<path fill="#000" d="M12 8.2 15.3 12 12 15.8 8.7 12 12 8.2Z"/>'
    "</svg>"
)


class _Handler(SimpleHTTPRequestHandler):
    extra_icons_dir: Path | None = None
    server_version = "MtgChecklist"
    sys_version = ""

    def log_message(self, fmt, *args):  # silence request logs
        log.debug("%s - %s", self.address_string(), fmt % args)

    def end_headers(self):
        self.send_header("Cache-Control", getattr(self, "_cache_control", "no-store"))
        self.send_header("X-Content-Type-Options", "nosniff")
        super().end_headers()

    def _send_bytes(self, body: bytes, content_type: str, cache: str):
        self._cache_control = cache
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        try:
            self.wfile.write(body)
        except (ConnectionError, OSError):
            pass

    def _serve_icon(self, code: str):
        candidates = [Path(self.directory) / "icons" / f"set_{code}.svg"]
        if self.extra_icons_dir:
            candidates.append(Path(self.extra_icons_dir) / f"set_{code}.svg")
        for path in candidates:
            try:
                if path.is_file():
                    body = path.read_bytes()
                    if len(body) > 40:
                        self._send_bytes(body, "image/svg+xml; charset=utf-8", "no-cache")
                        return
            except OSError:
                continue
        self._send_bytes(FALLBACK_ICON.encode("utf-8"), "image/svg+xml; charset=utf-8", "no-cache")

    def do_GET(self):
        self._cache_control = "no-store"
        try:
            path = unquote(urlsplit(self.path).path)
        except Exception:  # noqa: BLE001
            path = self.path
        match = ICON_ROUTE_RE.match(path)
        if match:
            self._serve_icon(match.group(1))
            return
        if path == "/":
            self.path = "/index.html"
        super().do_GET()


class LocalServer:
    def __init__(self, web_dir: Path, extra_icons_dir: Path | None = None):
        handler = partial(_Handler, directory=str(web_dir))
        _Handler.extra_icons_dir = extra_icons_dir
        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        self.httpd.daemon_threads = True
        self.port = self.httpd.server_address[1]
        self.url = f"http://127.0.0.1:{self.port}/index.html"
        self._thread = threading.Thread(target=self.httpd.serve_forever, name="local-web", daemon=True)

    def start(self):
        self._thread.start()
        log.info("Local UI server at %s", self.url)

    def stop(self):
        try:
            self.httpd.shutdown()
            self.httpd.server_close()
        except Exception:  # noqa: BLE001
            pass
