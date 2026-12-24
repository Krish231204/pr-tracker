from datetime import datetime, timezone

import pytest

from pr_tracker.issues import describe_issue, get_issue_status, issue_activity, list_issues

from .test_details import face, said

NOW = datetime(2026, 12, 9, 12, tzinfo=timezone.utc)


def linked(author, day=2, state='OPEN', number=8, private=False):
    return {'number': number, 'title': 'Fix it', 'state': state, 'createdAt': f'2026-12-{day:02}T12:00:00Z',
            'repository': {'nameWithOwner': 'o/r', 'isPrivate': private}, 'author': author and {'login': author}}


def make_issue(*, comments=(), pulls=(), assigned=(), number=5, closed_by=None, closer=None, reason='COMPLETED'):
    """Build an issue as GitHub returns it, opened by krish on 1 December."""
    closing = [{'actor': closed_by, 'closer': closer}] if closed_by else []
    return {
        'number': number, 'title': 'It breaks', 'url': f'https://github.com/o/r/issues/{number}',
        'state': 'CLOSED' if closing else 'OPEN', 'stateReason': reason if closing else None,
        'createdAt': '2026-12-01T12:00:00Z', 'updatedAt': '2026-12-01T12:00:00Z',
        'closedAt': '2026-12-08T12:00:00Z' if closing else None,
        'repository': {'nameWithOwner': 'o/r', 'hasDiscussionsEnabled': False, 'owner': {'avatarUrl': 'https://avatars.example/o'}},
        'assignees': {'nodes': [{'login': login} for login in assigned]},
        'comments': {'nodes': list(comments)}, 'latestComments': {'nodes': list(comments)}, 'conversation': {'nodes': list(comments)},
        'closedByPullRequestsReferences': {'nodes': list(pulls)},
        'closings': {'nodes': closing},
        'bodyHTML': '<p>Look</p>', 'author': face('krish'), 'milestone': None, 'labels': {'nodes': [{'name': 'bug'}]},
    }


@pytest.mark.parametrize('issue, waiting_on, step, people, day', [
    (make_issue(), 'maintainer', 'no_reply', [], 1),
    (make_issue(comments=[said('ci', 2, kind='Bot'), said(None, 3)]), 'maintainer', 'no_reply', [], 1),
    (make_issue(comments=[said('ann', 3)]), 'you', 'answer', ['ann'], 3),
    (make_issue(comments=[said('ann', 3), said('Krish', 4)]), 'maintainer', 'reply', ['ann'], 4),
    (make_issue(comments=[said('ann', 3)], pulls=[linked('krish', 4)]), 'pull', 'own_pull', [], 4),  # the fix is the answer
    (make_issue(comments=[said('ann', 5)], pulls=[linked('krish', 4)]), 'you', 'answer', ['ann'], 5),
    (make_issue(pulls=[linked('bob', 6)]), 'pull', 'their_pull', ['bob'], 6),
    (make_issue(pulls=[linked(None, 6)]), 'pull', 'their_pull', ['ghost'], 6),
    (make_issue(pulls=[linked('bob', 6, state='MERGED')]), 'maintainer', 'no_reply', [], 1),
    (make_issue(assigned=['KRISH']), 'you', 'yours', [], 1),
    (make_issue(assigned=['ann', 'bob']), 'maintainer', 'assigned', ['ann', 'bob'], 1),
])
def test_what_an_issue_waits_on(issue, waiting_on, step, people, day):
    status = get_issue_status(issue, 'krish')
    assert (status['waiting_on'], status['step'], status['people'], status['since'].day) == (waiting_on, step, people, day)


def test_issues_that_need_an_answer_come_first():
    issues = [make_issue(number=1, comments=[said('ann', 2), said('krish', 6)]), make_issue(number=2),
              make_issue(number=3, comments=[said('ann', 7)])]
    listed = list_issues(issues, 'krish', NOW)
    assert [(issue['number'], issue['step'], issue['days']) for issue in listed] == [(3, 'answer', 2), (2, 'no_reply', 8), (1, 'reply', 3)]


@pytest.mark.parametrize('issue, kinds', [
    (make_issue(comments=[said('ann', 2), said('krish', 3)]), ['comment']),
    (make_issue(closed_by=face('ann'), closer={}), ['closed']),  # closed with a commit
    (make_issue(closed_by=face('ann'), closer={'author': {'login': 'bob'}}), ['closed']),
    (make_issue(closed_by=face('ann'), closer={'author': {'login': 'krish'}}), []),  # the merged pull request says it already
    (make_issue(closed_by=face('Krish')), []),
])
def test_news_about_issues(issue, kinds):
    news = list(issue_activity(issue, 'krish'))
    assert [item['kind'] for item in news] == kinds
    assert all(item['issue'] and item['number'] == 5 for item in news)


def test_page_of_an_issue():
    page = describe_issue(make_issue(comments=[said('ann', 3)], pulls=[linked('bob')]), NOW)
    assert (page['state'], page['status']['step'], page['status']['days'], page['labels']) == ('open', 'answer', 6, ['bug'])
    assert page['pulls'] == [{'repository': 'o/r', 'number': 8, 'title': 'Fix it', 'state': 'open'}]
    page = describe_issue(make_issue(comments=[said('ann', 3)], closed_by=face('ann'), reason='NOT_PLANNED'), NOW)
    assert (page['state'], page['status']) == ('closed', None)
    assert [(item['kind'], item.get('reason')) for item in page['timeline']] == [('closed', 'not_planned'), ('comment', None)]
