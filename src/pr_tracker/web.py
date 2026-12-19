"""The data behind the web page."""

import re
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from typing import Any

from .github import GitHub, GitHubError, find_token
from .report import sort_open
from .status import Status, get_status

LOGIN = re.compile(r'[A-Za-z0-9_-]{1,39}')
# every further page of results would keep the visitor waiting for another one to three seconds
MAX_MERGED = 200
MAX_OPEN = 25


def respond(login: str) -> tuple[int, dict[str, Any]]:
    """Return the HTTP status and the JSON body for a GitHub login."""
    if not LOGIN.fullmatch(login):
        return 400, {'error': 'That is not a valid GitHub username.'}
    try:
        payload = build_payload(GitHub(find_token()), login, datetime.now(timezone.utc))
    except GitHubError as e:
        print(f'pr-tracker: {e}', file=sys.stderr)  # the visitor gets no details
        if e.kind == 'NO_TOKEN':
            return 500, {'error': 'This server has no GitHub token yet. Set GITHUB_TOKEN and deploy again.'}
        if e.kind == 'RATE_LIMITED':
            return 503, {'error': 'GitHub is limiting requests right now. Try again in a few minutes.'}
        return 502, {'error': 'GitHub did not answer. Try again in a moment.'}
    if payload is None:
        return 404, {'error': f'GitHub has no user called {login}. Check the spelling.'}
    return 200, payload


def build_payload(github: GitHub, login: str, now: datetime) -> dict[str, Any] | None:
    """Collect everything the page shows, or return ``None`` if the user does not exist."""
    with ThreadPoolExecutor(max_workers=3) as pool:
        user_future = pool.submit(github.user, login)
        merged_future = pool.submit(github.merged, login, MAX_MERGED)
        open_future = pool.submit(github.open, login, MAX_OPEN)
        if (user := user_future.result()) is None:
            return None
        merged, merged_total = merged_future.result()
        open_prs, open_total = open_future.result()
    return {
        'user': {'login': user['login'], 'name': user['name'] or user['login'], 'avatar': user['avatarUrl']},
        'merged': {
            'total': merged_total,
            'items': [{'repository': pr['repository']['nameWithOwner'], 'month': pr['mergedAt'][:7]} for pr in merged],
        },
        'open': {
            'total': open_total,
            'items': [_to_dict(status, now) for status in sort_open([get_status(pr, login) for pr in open_prs])],
        },
        'month': now.strftime('%Y-%m'),
    }


def _to_dict(status: Status, now: datetime) -> dict[str, Any]:
    return {
        'repository': status.repo,
        'number': status.number,
        'title': status.title,
        'url': status.url,
        'waiting_on': status.waiting_on,
        'step': status.step,
        'people': status.people,
        'teams': status.teams,
        'days': status.days(now),
    }
