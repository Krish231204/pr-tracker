"""The Vercel function behind the web page: GET /api/report?user=LOGIN"""

import json
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))

from pr_tracker.web import respond  # noqa: E402


class handler(BaseHTTPRequestHandler):  # Vercel looks for this name
    """Answer with the report of one user."""

    def do_GET(self) -> None:
        """Handle a GET request."""
        login = parse_qs(urlparse(self.path).query).get('user', [''])[0].strip()
        status, payload = respond(login)
        body = json.dumps(payload).encode()
        self.send_response(status)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(body)))
        # Vercel keeps a good answer for five minutes, so repeated visits don't use up GitHub's limit
        self.send_header('Cache-Control', 's-maxage=300, stale-while-revalidate=600' if status == 200 else 'no-store')
        self.end_headers()
        self.wfile.write(body)


if __name__ == '__main__':  # for local development, see README.md
    ThreadingHTTPServer(('127.0.0.1', 8000), handler).serve_forever()
