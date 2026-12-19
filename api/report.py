"""The entry point of the API on Vercel: GET /api/report?user=LOGIN"""

import sys
from pathlib import Path
from wsgiref.simple_server import make_server

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))

from pr_tracker.web import app  # noqa: E402

if __name__ == '__main__':  # for local development, see README.md
    make_server('127.0.0.1', 8000, app).serve_forever()
