"""Decide what each open pull request is waiting on."""

from collections import Counter
from collections.abc import Iterator, Sequence
from dataclasses import dataclass, replace
from datetime import datetime
from typing import Any

from .rules import OPEN_LIMITS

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
    'place': 'merge or close another one first',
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
    failing: tuple[str, ...] = ()  # names of the failing checks
    approved: bool = False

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

    def to_dict(self, now: datetime) -> dict[str, Any]:
        """Return what the web page needs."""
        return {
            'waiting_on': self.waiting_on,
            'step': self.step,
            'people': self.people,
            'teams': self.teams,
            'failing': self.failing,
            'approved': self.approved,
            'days': self.days(now),
        }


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
        if is_person(comment['author']):
            yield _Event(parse_time(comment['createdAt']), comment['author']['login'])
    for review in pr['reviews']['nodes']:
        if is_person(review['author']) and review['submittedAt']:
            yield _Event(parse_time(review['submittedAt']), review['author']['login'], review['state'])


def same_login(login: str, other: str) -> bool:
    """Compare two logins the way GitHub does, which ignores case."""
    return login.lower() == other.lower()


def is_person(author: dict[str, Any] | None) -> bool:
    """Return whether someone wrote this, and not a bot or a deleted account."""
    return author is not None and author['__typename'] != 'Bot'


def _checks(commit: dict[str, Any]) -> str:
    # A first-time contributor's workflows do not run until a maintainer approves them.
    # The rollup leaves them out, so it can say SUCCESS although no test has run.
    if any(suite['conclusion'] == 'ACTION_REQUIRED' for suite in commit['checkSuites']['nodes']):
        return 'needs approval'
    rollup = commit['statusCheckRollup']
    return CHECKS.get(rollup['state'], 'none') if rollup else 'none'


def wait_for_place(status: Status, ready: int, limit: int | None) -> Status:
    """Correct the status of a draft that can't be marked as ready, because the repository allows no more."""
    if status.step == 'draft' and limit is not None and ready >= limit:
        return replace(status, waiting_on='maintainer', step='place')
    return status


def is_failing(check: dict[str, Any]) -> bool:
    """Return whether a check run or a commit status has failed."""
    return (check.get('conclusion') or check.get('state')) in {'FAILURE', 'ERROR', 'TIMED_OUT', 'STARTUP_FAILURE'}


def get_status(pr: dict[str, Any], me: str) -> Status:
    """Work out who has to act next on an open pull request."""
    commit = pr['commits']['nodes'][0]['commit']
    checks = _checks(commit)
    details = pr.get('checks', [])
    failing = [check for check in details if is_failing(check)]
    if checks == 'fail' and failing and any(check['isRequired'] for check in details) \
            and not any(check['isRequired'] for check in failing):
        checks = 'pass'  # the repository says which checks it requires, and all of those are fine
    events = sorted(_events(pr), key=lambda event: event.at)
    mine = [event.at for event in events if same_login(event.login, me)] + [parse_time(pr['createdAt'])]
    if same_login((commit['author']['user'] or {}).get('login', ''), me):
        mine.append(parse_time(commit['committedDate']))
    my_last = max(mine)
    theirs = [event for event in events if not same_login(event.login, me)]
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
        failing=tuple(check.get('name') or check['context'] for check in failing),
        approved=approved,
    )


def get_statuses(pulls: Sequence[dict[str, Any]], me: str) -> list[Status]:
    """Work out the status of all open pull requests of one person."""
    ready = Counter(pull['repository']['nameWithOwner'] for pull in pulls if not pull['isDraft'])
    names = [pull['repository']['nameWithOwner'] for pull in pulls]
    return [wait_for_place(get_status(pull, me), ready[name], OPEN_LIMITS.get(name.lower()))
            for name, pull in zip(names, pulls, strict=True)]
