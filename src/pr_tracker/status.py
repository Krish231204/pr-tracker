"""Decide what each open pull request is waiting on."""

from collections.abc import Iterator
from dataclasses import dataclass
from datetime import datetime
from typing import Any

CHECKS = {'SUCCESS': 'pass', 'FAILURE': 'fail', 'ERROR': 'fail', 'PENDING': 'running', 'EXPECTED': 'running'}


@dataclass(frozen=True)
class Status:
    """What one open pull request needs next."""
    repo: str
    number: int
    title: str
    url: str
    checks: str
    waiting_on: str  # 'you', 'maintainer' or 'CI'
    action: str
    since: datetime

    def days(self, now: datetime) -> int:
        """Return the number of full days since the last step."""
        return max((now - self.since).days, 0)


@dataclass(frozen=True)
class _Event:
    at: datetime
    login: str
    state: str = ''


def parse_time(value: str) -> datetime:
    """Parse a timestamp as GitHub writes it."""
    return datetime.fromisoformat(value.replace('Z', '+00:00'))


def _events(pr: dict[str, Any]) -> Iterator[_Event]:
    """Yield the comments and reviews written by people, not by bots."""
    comments = list(pr['comments']['nodes'])
    for thread in pr['reviewThreads']['nodes']:
        comments += thread['comments']['nodes']
    for comment in comments:
        if _is_person(comment['author']):
            yield _Event(parse_time(comment['createdAt']), comment['author']['login'])
    for review in pr['reviews']['nodes']:
        if _is_person(review['author']) and review['submittedAt']:
            yield _Event(parse_time(review['submittedAt']), review['author']['login'], review['state'])


def _same(login: str, other: str) -> bool:
    return login.lower() == other.lower()  # GitHub logins ignore case


def _is_person(author: dict[str, Any] | None) -> bool:
    return author is not None and author['__typename'] != 'Bot'


def _checks(commit: dict[str, Any]) -> str:
    # A first-time contributor's workflows do not run until a maintainer approves them.
    # The rollup leaves them out, so it can say SUCCESS although no test has run.
    if any(suite['conclusion'] == 'ACTION_REQUIRED' for suite in commit['checkSuites']['nodes']):
        return 'needs approval'
    rollup = commit['statusCheckRollup']
    return CHECKS.get(rollup['state'], 'none') if rollup else 'none'


def get_status(pr: dict[str, Any], me: str) -> Status:
    """Work out who has to act next on an open pull request."""
    commit = pr['commits']['nodes'][0]['commit']
    checks = _checks(commit)
    events = sorted(_events(pr), key=lambda event: event.at)
    mine = [event.at for event in events if _same(event.login, me)] + [parse_time(pr['createdAt'])]
    if _same((commit['author']['user'] or {}).get('login', ''), me):
        mine.append(parse_time(commit['committedDate']))
    my_last = max(mine)
    theirs = [event for event in events if not _same(event.login, me)]
    last = theirs[-1] if theirs else None
    approved = pr['reviewDecision'] == 'APPROVED' or (last is not None and last.state == 'APPROVED')

    since = my_last
    if pr['mergeable'] == 'CONFLICTING':
        waiting_on, action = 'you', 'resolve the merge conflict'
    elif checks == 'fail':
        waiting_on, action = 'you', 'fix the failing checks'
    elif last and last.at > my_last and last.state != 'APPROVED':
        waiting_on, action, since = 'you', f'answer {last.login}', last.at
    elif pr['isDraft']:
        waiting_on, action = 'you', 'mark it ready for review'
    elif checks == 'needs approval':
        waiting_on, action = 'maintainer', 'approve the CI run'
    elif checks == 'running':
        waiting_on, action = 'CI', 'finish the checks'
    elif approved:
        waiting_on, action = 'maintainer', 'merge it'
        since = max(my_last, last.at) if last else my_last
    else:
        waiting_on, action = 'maintainer', _review_action(pr, theirs)
    return Status(
        repo=pr['repository']['nameWithOwner'],
        number=pr['number'],
        title=pr['title'],
        url=pr['url'],
        checks=checks,
        waiting_on=waiting_on,
        action=action,
        since=since,
    )


def _review_action(pr: dict[str, Any], theirs: list[_Event]) -> str:
    reviewers = [event.login for event in theirs if event.state]
    if reviewers:
        return f'review again ({reviewers[-1]})'
    requested = [node['requestedReviewer'] for node in pr['reviewRequests']['nodes']]
    names = [reviewer.get('login') or reviewer.get('name') for reviewer in requested if reviewer]
    return f'review ({", ".join(names)})' if names else 'review'
