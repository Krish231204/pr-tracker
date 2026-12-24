from datetime import datetime, timezone

import pytest

from pr_tracker.details import activity, describe_checks, describe_pull, describe_repository

from .test_status import make_pr

NOW = datetime(2026, 12, 4, 12, tzinfo=timezone.utc)


def face(login, kind='User'):
    return {'__typename': kind, 'login': login, 'avatarUrl': f'https://avatars.example/{login}'}


def said(login, day, text='Hello', kind='User'):
    return {'createdAt': f'2026-12-{day:02}T12:00:00Z', 'url': f'https://github.com/o/r/pull/7#{day}',
            'bodyText': text, 'bodyHTML': f'<p>{text}</p>', 'author': login and face(login, kind)}


def reviewed(login, day, state, text=''):
    return {**said(login, day, text), 'bodyHTML': text, 'state': state, 'submittedAt': f'2026-12-{day:02}T12:00:00Z'}


def test_activity_holds_what_other_people_said():
    pull = {**make_pr(),
            'latestComments': {'nodes': [said('krish', 1), said('ann', 2, 'word ' * 60), said('ci', 3, kind='Bot')]},
            'latestReviews': {'nodes': [reviewed('ann', 4, 'APPROVED'), reviewed('ann', 5, 'COMMENTED')]},
            'latestThreads': {'nodes': [{'comments': {'nodes': [said(None, 6)]}}]}}
    items = list(activity(pull, 'Krish'))
    assert [(item['kind'], item['author']['login']) for item in items] == [('comment', 'ann'), ('approved', 'ann'), ('code', 'ghost')]
    assert items[0]['text'].endswith('word…')
    assert len(items[0]['text']) <= 221


def make_details(**changes):
    return {**make_pr(), 'state': 'OPEN', 'mergedAt': None, 'closedAt': None, 'bodyHTML': '<p>Why</p>', 'additions': 3,
            'deletions': 1, 'changedFiles': 1, 'author': face('krish'), 'mergedBy': None, 'milestone': None,
            'files': {'nodes': [{'path': 'a.py', 'additions': 3, 'deletions': 1}]},
            'closingIssuesReferences': {'nodes': []},
            'conversation': {'nodes': [said('ann', 2)]},
            'reviewed': {'nodes': [reviewed('ann', 3, 'COMMENTED'), reviewed('ann', 4, 'CHANGES_REQUESTED')]},
            'threads': {'nodes': [{'isResolved': False, 'path': 'a.py', 'line': 4, 'comments': {'nodes': [said('ann', 3), said('krish', 5)]}}]},
            'pushed': {'nodes': [{'commit': {'committedDate': '2026-12-01T12:00:00Z', 'messageHeadline': 'Fix', 'url': 'u'}}]},
            **changes}


def test_pull_request_with_the_latest_first():
    page = describe_pull(make_details(), [], 0, NOW)
    assert [item['kind'] for item in page['timeline']] == ['thread', 'changes_requested', 'comment', 'commit']
    assert page['state'] == 'open'
    assert (page['status']['waiting_on'], page['status']['days']) == ('maintainer', 3)


def test_merged_pull_request_waits_on_nobody():
    page = describe_pull(make_details(state='MERGED', mergedAt='2026-12-06T12:00:00Z', closedAt='2026-12-06T12:00:00Z',
                                      mergedBy=face('ann')), [], 0, NOW)
    assert (page['state'], page['status'], page['timeline'][0]['kind']) == ('merged', None, 'merged')


@pytest.mark.parametrize('ready, step', [(2, 'place'), (1, 'draft')])
def test_draft_in_a_repository_with_a_limit(ready, step):
    pull = make_details(isDraft=True)
    pull['repository']['nameWithOwner'] = 'PrefectHQ/prefect'
    page = describe_pull(pull, [], ready, NOW)
    assert (page['state'], page['limit'], page['status']['step']) == ('draft', 2, step)


def test_checks():
    checks = [
        {'name': 'lint', 'status': 'COMPLETED', 'conclusion': 'SUCCESS', 'detailsUrl': 'a', 'isRequired': True},
        {'name': 'docs', 'status': 'COMPLETED', 'conclusion': 'SKIPPED', 'detailsUrl': 'b', 'isRequired': False},
        {'name': 'tests', 'status': 'IN_PROGRESS', 'conclusion': None, 'detailsUrl': 'c', 'isRequired': True},
        {'context': 'old', 'state': 'FAILURE', 'targetUrl': 'd', 'isRequired': False},
    ]
    assert describe_checks(checks) == {'passed': 1, 'running': ['tests'],
                                       'failing': [{'name': 'old', 'url': 'd', 'required': False}]}


def merged(association, days, author=None, by=None):
    return {'createdAt': '2026-12-01T00:00:00Z', 'mergedAt': f'2026-12-{1 + days:02}T00:00:00Z', 'authorAssociation': association,
            'author': author or face('ann'), 'mergedBy': by or face('bob')}


def make_repository(**changes):
    return {'nameWithOwner': 'o/r', 'url': 'u', 'owner': {'avatarUrl': 'a'}, 'description': None, 'primaryLanguage': None,
            'stargazerCount': 5, 'hasDiscussionsEnabled': False, 'contributingGuidelines': None, 'pullRequestTemplates': None,
            'isSecurityPolicyEnabled': False, 'securityPolicyUrl': 's', 'codeOfConduct': None, 'latestRelease': None,
            'milestones': {'nodes': []}, 'openPulls': {'totalCount': 0, 'nodes': []}, 'mergedPulls': {'nodes': []},
            'starters': {'totalCount': 0, 'nodes': []}, **changes}


def test_pace_looks_at_outside_people_only():
    pulls = [merged('CONTRIBUTOR', 2), merged('NONE', 4), merged('MEMBER', 20), merged('NONE', 25, author=face('bot', 'Bot')),
             merged('CONTRIBUTOR', 9, by=face('merge-bot', 'Bot'))]
    pace = describe_repository(make_repository(mergedPulls={'nodes': pulls}))['pace']
    assert (pace['sample'], pace['outside'], pace['days']) == (5, 3, 4.0)
    assert [(merger['login'], merger['count']) for merger in pace['mergers']] == [('bob', 4)]
    assert pace['by_bots'] is False


def test_pace_says_when_a_bot_merges():
    pulls = [merged('NONE', 2, by=face('merge-bot', 'Bot')), merged('NONE', 2, by=face('merge-bot', 'Bot')), merged('NONE', 2)]
    assert describe_repository(make_repository(mergedPulls={'nodes': pulls}))['pace']['by_bots'] is True


def test_repository_without_anything():
    page = describe_repository(make_repository())
    assert (page['guide'], page['checklist'], page['rules'], page['limit'], page['security']) == (None, [], [], None, None)
    assert page['pace'] == {'sample': 0, 'outside': 0, 'days': None, 'by_bots': False, 'mergers': []}
