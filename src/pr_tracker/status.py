"""Decide what each open pull request is waiting on."""

from collections.abc import Iterator
from dataclasses import dataclass
from datetime import datetime
from typing import Any

STEPS = {
    'conflict': 'resolve the merge conflict',
    'failing': 'fix the failing checks',
    'answer': 'answer',
    'draft': 'mark it ready for review',
    'approve_ci': 'approve the CI run',
    'running': 'finish the checks',
    'merge': 'merge it',
    'review': 'review',
    'review_again': 'review again',
}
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
    step: str  # a key of STEPS
    since: datetime
    people: tuple[str, ...] = ()  # logins of those who are asked, or who asked
    teams: tuple[str, ...] = ()

    @property
    def action(self) -> str:
        """The next step in words, with the names of the people it is about."""
        names = ', '.join(self.people + self.teams)
        if self.step == 'answer':
            return f'answer {names}'
        return f'{STEPS[self.step]} ({names})' if names else STEPS[self.step]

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
    people: tuple[str, ...] = ()
    teams: tuple[str, ...] = ()
    if pr['mergeable'] == 'CONFLICTING':
        waiting_on, step = 'you', 'conflict'
    elif checks == 'fail':
        waiting_on, step = 'you', 'failing'
    elif last and last.at > my_last and last.state != 'APPROVED':
        waiting_on, step, since, people = 'you', 'answer', last.at, (last.login,)
    elif pr['isDraft']:
        waiting_on, step = 'you', 'draft'
    elif checks == 'needs approval':
        waiting_on, step = 'maintainer', 'approve_ci'
    elif checks == 'running':
        waiting_on, step = 'CI', 'running'
    elif approved:
        waiting_on, step = 'maintainer', 'merge'
        since = max(my_last, last.at) if last else my_last
    elif reviewers := [event.login for event in theirs if event.state]:
        waiting_on, step, people = 'maintainer', 'review_again', (reviewers[-1],)
    else:
        waiting_on, step = 'maintainer', 'review'
        requested = [node['requestedReviewer'] or {} for node in pr['reviewRequests']['nodes']]
        people = tuple(reviewer['login'] for reviewer in requested if 'login' in reviewer)
        teams = tuple(reviewer['name'] for reviewer in requested if 'name' in reviewer)
    return Status(
        repo=pr['repository']['nameWithOwner'],
        number=pr['number'],
        title=pr['title'],
        url=pr['url'],
        checks=checks,
        waiting_on=waiting_on,
        step=step,
        since=since,
        people=people,
        teams=teams,
    )
