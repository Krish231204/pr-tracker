"""The data behind the web page."""

import json
import re
import sys
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from http import HTTPStatus
from typing import Any
from urllib.parse import parse_qs

from .badges import get_badges, is_coauthored, read_profile
from .details import activity, describe_pull, describe_repository, person
from .github import GitHub, GitHubError, find_token
from .issues import describe_issue, issue_activity, list_issues
from .report import sort_open
from .rules import OPEN_LIMITS
from .status import Status, get_statuses, parse_time

LOGIN = re.compile(r'[A-Za-z0-9_-]{1,39}')
REPOSITORY = re.compile(r'[A-Za-z0-9_-]{1,39}/[A-Za-z0-9_.-]{1,100}')
NUMBER = re.compile(r'[1-9][0-9]{0,8}')
# every further page of results would keep the visitor waiting for another one to three seconds
MAX_MERGED = 200
MAX_OPEN = 25
MAX_CLOSED = 10
MAX_AUTHORS = 100  # these take longer, because every commit is looked at
MAX_ACTIVITY = 20
# how long Vercel keeps a good answer, in seconds, so that repeated visits don't use up GitHub's limit
KEEP = {'report': 300, 'badges': 900, 'coauthor': 86400, 'pull': 120, 'issue': 120, 'repository': 1800}


def app(environ: dict[str, Any], start_response: Callable[..., Any]) -> list[bytes]:
    """The web application: answer the questions of the page with JSON."""
    prefix, _, name = environ['PATH_INFO'].rstrip('/').rpartition('/')
    if prefix != '/api' or name not in KEEP:
        status, payload = 404, {'error': 'Not found.'}
    elif environ['REQUEST_METHOD'] not in {'GET', 'HEAD'}:
        status, payload = 405, {'error': 'Only GET is supported.'}
    else:
        query = parse_qs(environ.get('QUERY_STRING', ''))
        status, payload = respond(name, {key: values[0].strip() for key, values in query.items()})
    body = json.dumps(payload).encode()
    keep = f's-maxage={KEEP[name]}, stale-while-revalidate={2 * KEEP[name]}' if status == 200 else 'no-store'
    start_response(f'{status} {HTTPStatus(status).phrase}', [
        ('Content-Type', 'application/json; charset=utf-8'),
        ('Content-Length', str(len(body))),
        ('Cache-Control', keep),
    ])
    return [] if environ['REQUEST_METHOD'] == 'HEAD' else [body]


def respond(name: str, params: dict[str, str]) -> tuple[int, dict[str, Any]]:
    """Return the HTTP status and the JSON body for a question."""
    login, repository, number = (params.get(key, '') for key in ('user', 'repo', 'number'))
    if name in {'report', 'badges', 'coauthor'}:
        if not LOGIN.fullmatch(login):
            return 400, {'error': 'That is not a valid GitHub username.'}
        missing = f'GitHub has no user called {login}. Check the spelling.'
    else:
        if not REPOSITORY.fullmatch(repository):
            return 400, {'error': 'Write the repository as owner/name.'}
        if name in {'pull', 'issue'} and not NUMBER.fullmatch(number):
            return 400, {'error': 'That is not a valid number.'}
        what = {'pull': f'pull request {repository}#{number}', 'issue': f'issue {repository}#{number}'}.get(
            name, f'repository called {repository}')
        missing = f'GitHub has no public {what}. Check the spelling.'
    now = datetime.now(timezone.utc)
    try:
        github = GitHub(find_token(), public_only=True)
        if name == 'report':
            payload = build_report(github, login, now)
        elif name == 'badges':
            payload = build_badges(github, login, now)
        elif name == 'coauthor':
            payload = build_coauthor(github, login)
        elif name == 'pull':
            payload = build_pull(github, repository, int(number), now)
        elif name == 'issue':
            issue = github.issue(repository, int(number))
            payload = issue and describe_issue(issue, now)
        else:
            found = github.repository(repository)
            payload = found and describe_repository(found)
    except GitHubError as e:
        print(f'pr-tracker: {e}', file=sys.stderr)  # the visitor gets no details
        if e.kind == 'NO_TOKEN':
            return 500, {'error': 'This server has no GitHub token yet. Set GITHUB_TOKEN and deploy again.'}
        if e.kind == 'RATE_LIMITED':
            return 503, {'error': 'GitHub is limiting requests right now. Try again in a few minutes.'}
        return 502, {'error': 'GitHub did not answer. Try again in a moment.'}
    return (200, payload) if payload else (404, {'error': missing})


def build_report(github: GitHub, login: str, now: datetime) -> dict[str, Any] | None:
    """Collect a user's pull requests and issues, or return ``None`` if the user does not exist."""
    with ThreadPoolExecutor(max_workers=5) as pool:
        user_future = pool.submit(github.user, login)
        merged_future = pool.submit(github.merged, login, MAX_MERGED)
        open_future = pool.submit(github.open, login, MAX_OPEN)
        issues_future = pool.submit(github.issues, login, 'open', MAX_OPEN)
        closed_future = pool.submit(github.issues, login, 'closed', MAX_CLOSED)
        if (user := user_future.result()) is None:
            return None
        merged, merged_total = merged_future.result()
        open_prs, open_total = open_future.result()
        issues, issues_total = issues_future.result()
        closed_issues, _ = closed_future.result()
    by_number = {(pull['repository']['nameWithOwner'], pull['number']): pull for pull in open_prs}
    news = [item for pull in open_prs for item in activity(pull, login)]
    news += [item for issue in [*issues, *closed_issues] for item in issue_activity(issue, login)]
    latest = sorted(news, key=lambda item: parse_time(item['at']), reverse=True)
    repositories = {pull['repository']['nameWithOwner']: {
        'avatar': pull['repository']['owner']['avatarUrl'],
        'discussions': pull['repository']['hasDiscussionsEnabled'],
        'limit': OPEN_LIMITS.get(pull['repository']['nameWithOwner'].lower()),
    } for pull in [*merged, *open_prs, *issues]}
    return {
        'user': {'login': user['login'], 'name': user['name'] or user['login'], 'avatar': user['avatarUrl']},
        'merged': {
            'total': merged_total,
            'items': [{'repository': pull['repository']['nameWithOwner'], 'number': pull['number'],
                       'title': pull['title'], 'at': pull['mergedAt'], 'by': person(pull['mergedBy'])}
                      for pull in merged],
        },
        'open': {
            'total': open_total,
            'items': [_to_dict(status, by_number[status.repo, status.number], now)
                      for status in sort_open(get_statuses(open_prs, login))],
        },
        'issues': {'total': issues_total, 'items': list_issues(issues, login, now)},
        'activity': latest[:MAX_ACTIVITY],
        'repositories': repositories,
        'checked': now.isoformat(timespec='seconds'),
    }


def _to_dict(status: Status, pull: dict[str, Any], now: datetime) -> dict[str, Any]:
    return {'repository': status.repo, 'number': status.number, 'title': status.title, 'draft': pull['isDraft'],
            'updated': pull['updatedAt'], **status.to_dict(now)}


def build_badges(github: GitHub, login: str, now: datetime) -> dict[str, Any] | None:
    """Collect a user's achievements and what is missing for the next ones."""
    with ThreadPoolExecutor(max_workers=5) as pool:
        user_future = pool.submit(github.user, login)
        counts_future = pool.submit(github.counts, login)
        merged_future = pool.submit(github.merged_anywhere, login, MAX_AUTHORS)
        others_future = pool.submit(github.merged_for_others, login, MAX_AUTHORS)
        profile_future = pool.submit(github.profile_page, login)
        if user_future.result() is None:
            return None
        user, profile = counts_future.result(), profile_future.result()
        (merged, merged_total), others = merged_future.result(), others_future.result()
    starred = next(iter(user['repositories']['nodes']), None)
    numbers = {
        'pull-shark': merged_total,
        'pair-extraordinaire': sum(is_coauthored(pull, login) for pull in [*merged, *others]),
        'galaxy-brain': user['repositoryDiscussionComments']['totalCount'],
        'starstruck': starred['stargazerCount'] if starred else 0,
    }
    earned = read_profile(profile, numbers)
    return {
        'readable': earned is not None,
        'badges': get_badges(earned, numbers),
        'pulls': {
            'own': user['own'],
            'open': user['open'],
            'recent': sum(parse_time(pull['mergedAt']) > now - timedelta(days=30) for pull in merged),
        },
        'top_repository': starred['nameWithOwner'] if starred and starred['stargazerCount'] else None,
        'developer_program': user['isDeveloperProgramMember'],
    }


def build_coauthor(github: GitHub, login: str) -> dict[str, Any] | None:
    """Write the line that names a user as the co-author of a commit."""
    if (user := github.user(login)) is None:
        return None
    name = re.sub(r'[<>\r\n]', '', user['name'] or '').strip() or user['login']
    # GitHub gives this address to everyone, so nobody has to tell their real one
    email = f'{user["databaseId"]}+{user["login"]}@users.noreply.github.com'
    return {'login': user['login'], 'avatar': user['avatarUrl'], 'line': f'Co-authored-by: {name} <{email}>'}


def build_pull(github: GitHub, repository: str, number: int, now: datetime) -> dict[str, Any] | None:
    """Collect everything about one pull request."""
    with ThreadPoolExecutor(max_workers=2) as pool:
        pull_future = pool.submit(github.pull, repository, number)
        checks_future = pool.submit(github.checks, repository, number)
        if (pull := pull_future.result()) is None:
            checks_future.exception()  # there is nothing to check, so its error does not matter
            return None
        checks = checks_future.result()
    ready = 0
    if pull['isDraft'] and pull['author'] and repository.lower() in OPEN_LIMITS:
        ready = github.count_ready(pull['author']['login'], repository)
    return describe_pull(pull, checks, ready, now)
