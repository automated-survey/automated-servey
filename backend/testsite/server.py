"""Serve the local test site: `python -m testsite.server --port 8765`.

Pages cover each case the browser assistant must handle: a survey page, CAPTCHA, sign-in,
declarations, access denied, a slow page and an off-allowlist redirect. POSTs to /submit are
counted so tests can prove the assistant never submits.
"""

import argparse
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

PAGES = Path(__file__).parent / "pages"


class SiteState:
    def __init__(self) -> None:
        self.submissions: list[str] = []
        self.lock = threading.Lock()


def make_handler(state: SiteState) -> type[BaseHTTPRequestHandler]:
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_: object) -> None:  # keep test output quiet
            pass

        def _send(self, code: int, body: str, ctype: str = "text/html; charset=utf-8") -> None:
            data = body.encode()
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self) -> None:  # noqa: N802 - http.server API
            path = self.path.split("?")[0].strip("/") or "index"
            if path == "restricted":
                self._send(403, "<h1>Access denied</h1>")
                return
            if path == "slow":
                time.sleep(5)
            if path == "redirect-out":
                self.send_response(302)
                self.send_header("Location", "https://example.com/")
                self.end_headers()
                return
            file = PAGES / f"{path}.html"
            if path == "slow":
                file = PAGES / "index.html"
            if not file.resolve().is_relative_to(PAGES.resolve()) or not file.exists():
                self._send(404, "<h1>Not found</h1>")
                return
            self._send(200, file.read_text())

        def do_POST(self) -> None:  # noqa: N802
            length = int(self.headers.get("Content-Length") or 0)
            body = self.rfile.read(length).decode(errors="replace")
            with state.lock:
                state.submissions.append(body)
            self._send(200, "<h1>Thank you for completing this survey</h1>")

    return Handler


def start(port: int = 0) -> tuple[ThreadingHTTPServer, SiteState]:
    state = SiteState()
    server = ThreadingHTTPServer(("127.0.0.1", port), make_handler(state))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, state


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--port", type=int, default=8765)
    args = ap.parse_args()
    srv, _ = start(args.port)
    print(f"Test site on http://127.0.0.1:{srv.server_address[1]}/ (Ctrl+C to stop)")
    try:
        threading.Event().wait()
    except KeyboardInterrupt:
        srv.shutdown()
