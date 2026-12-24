"""The entry point of the API on Vercel. It answers everything under /api/."""

import sys
from pathlib import Path
from socketserver import ThreadingMixIn
from wsgiref.simple_server import WSGIServer, make_server

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))

from pr_tracker.web import app

if __name__ == '__main__':  # for local development, see README.md
    class Server(ThreadingMixIn, WSGIServer):
        """Answer several requests at once, because the page sends them at the same time."""
        daemon_threads = True

    make_server('127.0.0.1', 8000, app, server_class=Server).serve_forever()
