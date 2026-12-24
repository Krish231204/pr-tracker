"""Decide what each open issue is waiting on, and collect what the web page shows about it."""

from collections.abc import Iterator, Sequence
from datetime import datetime
from typing import Any

from .details import activity, person
from .status import is_person, parse_time, same_login


def get_issue_status(issue: dict[str, Any], me: str) -> dict[str, Any]:
    """Work out who has to act next on an open issue that ``me`` opened."""
    pulls = [pull for pull in issue['closedByPullRequestsReferences']['nodes'] if pull['state'] == 'OPEN']
    own = [pull for pull in pulls if _is_by(pull, me)]
    said = sorted((parse_time(comment['createdAt']), comment['author']['login'])
                  for comment in issue['comments']['nodes'] if is_person(comment['author']))
    # opening a pull request for the issue answers what was said before
    my_last = max([parse_time(issue['createdAt']), *(parse_time(pull['createdAt']) for pull in own),
                   *(at for at, login in said if same_login(login, me))])
    theirs = [(at, login) for at, login in said if not same_login(login, me)]
    assignees = [assignee['login'] for assignee in issue['assignees']['nodes']]

    waiting_on, since, people, pull = 'maintainer', my_last, [], None
    if theirs and theirs[-1][0] > my_last:
        waiting_on, step, since, people = 'you', 'answer', theirs[-1][0], [theirs[-1][1]]
    elif own:
        waiting_on, step, pull = 'pull', 'own_pull', own[-1]
    elif pulls:
        waiting_on, step, pull = 'pull', 'their_pull', pulls[-1]
        since, people = parse_time(pull['createdAt']), [(pull['author'] or {'login': 'ghost'})['login']]
    elif any(same_login(login, me) for login in assignees):
        waiting_on, step = 'you', 'yours'
    elif assignees:
        step, people = 'assigned', assignees
    elif theirs:
        step, people = 'reply', [theirs[-1][1]]
    else:
        step = 'no_reply'
    return {'waiting_on': waiting_on, 'step': step, 'people': people, 'since': since,
            'pull': pull and {'repository': pull['repository']['nameWithOwner'], 'number': pull['number']}}


def _is_by(pull: dict[str, Any], login: str) -> bool:
    return pull['author'] is not None and same_login(pull['author']['login'], login)


def _to_dict(status: dict[str, Any], now: datetime) -> dict[str, Any]:
    days = max((now - status['since']).days, 0)
    return {**{key: value for key, value in status.items() if key != 'since'}, 'days': days}


def list_issues(issues: Sequence[dict[str, Any]], me: str, now: datetime) -> list[dict[str, Any]]:
    """Describe the open issues of one person: first those that need an answer, then the ones that wait the longest."""
    found = [(issue, get_issue_status(issue, me)) for issue in issues]
    found.sort(key=lambda item: (item[1]['waiting_on'] != 'you', item[1]['since']))
    return [{'repository': issue['repository']['nameWithOwner'], 'number': issue['number'], 'title': issue['title'],
             'updated': issue['updatedAt'], **_to_dict(status, now)} for issue, status in found]


def issue_activity(issue: dict[str, Any], me: str) -> Iterator[dict[str, Any]]:
    """Yield what other people said about an issue, and that they closed it."""
    nothing: dict[str, Any] = {'nodes': []}
    for item in activity({**issue, 'latestReviews': nothing, 'latestThreads': nothing}, me):
        yield {**item, 'issue': True}
    closing = _closing(issue)
    by_me = closing['actor'] and same_login(closing['actor']['login'], me)
    if issue['state'] == 'CLOSED' and not by_me and not _is_by(closing['closer'] or {'author': None}, me):
        yield {'kind': 'closed', 'issue': True, 'at': issue['closedAt'], 'author': person(closing['actor']), 'url': issue['url'],
               'text': '', 'reason': (issue['stateReason'] or '').lower(), 'repository': issue['repository']['nameWithOwner'],
               'number': issue['number'], 'title': issue['title']}


def _closing(issue: dict[str, Any]) -> dict[str, Any]:
    closing = next((node for node in issue['closings']['nodes'] if node), {})
    # the closer is an empty object if it is a commit instead of a pull request
    return {'actor': closing.get('actor'), 'closer': closing.get('closer') if 'author' in (closing.get('closer') or {}) else None}


def describe_issue(issue: dict[str, Any], now: datetime) -> dict[str, Any]:
    """Collect what the page of an issue shows."""
    author = person(issue['author'])
    timeline = [{'kind': 'comment', 'at': comment['createdAt'], 'author': person(comment['author']),
                 'url': comment['url'], 'html': comment['bodyHTML']} for comment in issue['conversation']['nodes']]
    is_open = issue['state'] == 'OPEN'
    if not is_open:
        timeline.append({'kind': 'closed', 'issue': True, 'at': issue['closedAt'], 'url': issue['url'],
                         'author': person(_closing(issue)['actor']), 'reason': (issue['stateReason'] or '').lower()})
    return {
        'repository': issue['repository']['nameWithOwner'],
        'avatar': issue['repository']['owner']['avatarUrl'],
        'number': issue['number'],
        'title': issue['title'],
        'url': issue['url'],
        'state': issue['state'].lower(),
        'author': author,
        'created': issue['createdAt'],
        'updated': issue['updatedAt'],
        'status': _to_dict(get_issue_status(issue, author['login']), now) if is_open else None,
        'description': issue['bodyHTML'],
        'labels': [label['name'] for label in issue['labels']['nodes']],
        'assignees': [assignee['login'] for assignee in issue['assignees']['nodes']],
        'milestone': issue['milestone'],
        'pulls': [{'repository': pull['repository']['nameWithOwner'], 'number': pull['number'], 'title': pull['title'],
                   'state': pull['state'].lower()} for pull in issue['closedByPullRequestsReferences']['nodes']],
        'timeline': sorted(timeline, key=lambda item: parse_time(item['at']), reverse=True),
    }
