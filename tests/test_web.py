import json
from datetime import datetime, timezone
from wsgiref.util import setup_testing_defaults
from wsgiref.validate import validator

import pytest

from pr_tracker import web
from pr_tracker.github import GitHubError

from .test_badges import PROFILE, merged_with
from .test_details import face, make_details, make_repository, said
from .test_issues import make_issue
from .test_status import make_pr

NOW = datetime(2026, 12, 4, 12, tzinfo=timezone.utc)
USER = {'login': 'krish', 'name': None, 'databaseId': 42, 'avatarUrl': 'https://avatars.example/1'}


def listed(repository='o/r', number=7, said_last=(), **options):
    pull = {**make_pr(**options), 'number': number, 'latestComments': {'nodes': list(said_last)},
            'latestReviews': {'nodes': []}, 'latestThreads': {'nodes': []}}
    pull['repository']['nameWithOwner'] = repository
    return pull


class FakeGitHub:
    def __init__(self, user=USER, error=None, open_pulls=(), page=PROFILE, found=True, stars=0):
        self._stars = stars
        self._user, self._error, self._open, self._page, self._found = user, error, open_pulls, page, found

    def user(self, login):
        if self._error:
            raise self._error
        return self._user

    def merged(self, login, limit):
        repository = {'nameWithOwner': 'a/one', 'hasDiscussionsEnabled': False, 'owner': {'avatarUrl': 'https://avatars.example/a'}}
        return [{'number': 1, 'title': 'Add it', 'repository': repository, 'mergedAt': '2026-11-30T23:59:00Z',
                 'mergedBy': face('ann')}], 512

    def open(self, login, limit):
        return list(self._open), len(self._open)

    def issues(self, login, state, limit):
        return ([make_issue(comments=[said('cy', 4)])], 1) if state == 'open' else ([make_issue(closed_by=face('dan'), number=6)], 40)

    def issue(self, repository, number):
        if self._error:
            raise self._error
        return make_issue() if self._found else None

    def counts(self, login):
        return {'isDeveloperProgramMember': True, 'repositoryDiscussionComments': {'totalCount': 1}, 'own': 9, 'open': 7,
                'repositories': {'nodes': [{'nameWithOwner': 'krish/tool', 'stargazerCount': self._stars}]}}

    def merged_anywhere(self, login, limit):
        return [merged_with('krish'), merged_with('krish', 'ann'), merged_with('krish', 'ann', at='2026-10-01T00:00:00Z')], 31

    def merged_for_others(self, login, limit):
        return [merged_with('ann', 'krish'), merged_with('ann', 'bob')]

    def profile_page(self, login):
        return self._page

    def pull(self, repository, number):
        if self._error:
            raise self._error
        return make_details() if self._found else None

    def checks(self, repository, number):
        if not self._found:
            raise GitHubError('no such pull request', 'NOT_FOUND')
        return []

    def count_ready(self, login, repository):
        return 0

    def repository(self, repository):
        if self._error:
            raise self._error
        return make_repository() if self._found else None


@pytest.fixture
def serve(monkeypatch):
    """Answer with the given GitHub instead of the real one."""
    def use(github):
        monkeypatch.setattr(web, 'find_token', lambda: 'token')
        monkeypatch.setattr(web, 'GitHub', lambda token, public_only: github if public_only else pytest.fail('shows private data'))
    return use


def test_report():
    pulls = [listed(number=1, said_last=[said('ann', 2)]), listed(number=2, checks='FAILURE'), listed(number=3, said_last=[said('bob', 3)])]
    report = web.build_report(FakeGitHub(open_pulls=pulls), 'krish', NOW)
    assert report['user'] == {'login': 'krish', 'name': 'krish', 'avatar': 'https://avatars.example/1'}
    assert report['merged'] == {'total': 512, 'items': [{'repository': 'a/one', 'number': 1, 'title': 'Add it', 'at': '2026-11-30T23:59:00Z',
                                                         'by': {'login': 'ann', 'avatar': 'https://avatars.example/ann', 'bot': False}}]}
    assert [(pull['number'], pull['waiting_on'], pull['step'], pull['days']) for pull in report['open']['items']] == [
        (2, 'you', 'failing', 3), (1, 'maintainer', 'review', 3), (3, 'maintainer', 'review', 3)]
    assert [(item['number'], item['author']['login']) for item in report['activity']] == [(6, 'dan'), (5, 'cy'), (3, 'bob'), (1, 'ann')]
    assert (report['issues']['total'], [(issue['number'], issue['waiting_on']) for issue in report['issues']['items']]) == (1, [(5, 'you')])
    assert set(report['repositories']) == {'a/one', 'o/r'}


def test_report_knows_when_all_places_are_used():
    name = 'PrefectHQ/prefect'
    pulls = [listed(name, 1), listed(name, 2), listed(name, 3, draft=True), listed('o/r', 4, draft=True)]
    report = web.build_report(FakeGitHub(open_pulls=pulls), 'krish', NOW)
    assert {pull['number']: pull['step'] for pull in report['open']['items']} == {1: 'review', 2: 'review', 3: 'place', 4: 'draft'}
    assert report['repositories'][name]['limit'] == 2


def test_badges():
    badges = web.build_badges(FakeGitHub(), 'krish', NOW)
    counts = {badge['key']: badge['count'] for badge in badges['badges']}
    assert (badges['readable'], badges['developer_program'], badges['top_repository']) == (True, True, None)
    assert counts == {'pull-shark': 31, 'pair-extraordinaire': 3, 'galaxy-brain': 1, 'starstruck': 0,
                      'quickdraw': None, 'yolo': None, 'public-sponsor': None, 'mars-2020-contributor': None}
    assert badges['pulls'] == {'own': 9, 'open': 7, 'recent': 2}
    assert web.build_badges(FakeGitHub(page=None), 'krish', NOW)['readable'] is False
    assert web.build_badges(FakeGitHub(stars=3), 'krish', NOW)['top_repository'] == 'krish/tool'


@pytest.mark.parametrize('name, written', [(None, 'krish'), ('Krish G', 'Krish G'), ('<Kri\nsh>', 'Krish'), ('<>', 'krish')])
def test_coauthor_line(name, written):
    line = web.build_coauthor(FakeGitHub(user={**USER, 'name': name}), 'KRISH')['line']
    assert line == f'Co-authored-by: {written} <42+krish@users.noreply.github.com>'


@pytest.mark.parametrize('name, params', [
    *(('report', {'user': login}) for login in ('', 'a b', 'krish repo:x/y', '"x"', 'a' * 40)),
    ('badges', {'user': '../settings'}), ('coauthor', {'user': 'krish <x>'}),
    *(('repository', {'repo': repo}) for repo in ('', 'nicegui', 'a/b/c', 'a/b?x=1', 'a/"b"')),
    *((name, {'repo': 'o/r', 'number': number}) for name in ('pull', 'issue') for number in ('', '0', '-1', '1e5', '9' * 10)),
])
def test_invalid_questions_never_reach_github(monkeypatch, name, params):
    monkeypatch.setattr(web, 'find_token', lambda: pytest.fail('should not ask for a token'))
    assert web.respond(name, params)[0] == 400


@pytest.mark.parametrize('name, params', [
    ('report', {'user': 'krish'}), ('badges', {'user': 'krish'}), ('coauthor', {'user': 'krish'}),
    ('pull', {'repo': 'o/r', 'number': '7'}), ('issue', {'repo': 'o/r', 'number': '5'}), ('repository', {'repo': 'o/r'}),
])
@pytest.mark.parametrize('github, status', [
    (FakeGitHub(), 200),
    (FakeGitHub(user=None, found=False), 404),
    (FakeGitHub(error=GitHubError('secret detail', 'RATE_LIMITED')), 503),
    (FakeGitHub(error=GitHubError('secret detail')), 502),
])
def test_status_codes_without_details(serve, name, params, github, status):
    serve(github)
    code, payload = web.respond(name, params)
    assert code == status
    assert 'secret' not in str(payload)


def test_missing_token(monkeypatch):
    def find_token():
        raise GitHubError('No GitHub token found.', 'NO_TOKEN')

    monkeypatch.setattr(web, 'find_token', find_token)
    code, payload = web.respond('report', {'user': 'krish'})
    assert code == 500
    assert 'GITHUB_TOKEN' in payload['error']


@pytest.mark.parametrize('method, path, query, status, cached', [
    ('GET', '/api/report', 'user=%20krish%20', '200 OK', True),
    ('HEAD', '/api/report', 'user=krish', '200 OK', True),
    ('GET', '/api/badges', 'user=krish', '200 OK', True),
    ('GET', '/api/pull', 'repo=o%2Fr&number=7', '200 OK', True),
    ('GET', '/api/repository', 'repo=o/r', '200 OK', True),
    ('GET', '/api/report', '', '400 Bad Request', False),
    ('GET', '/api/other', 'user=krish', '404 Not Found', False),
    ('GET', '/report', 'user=krish', '404 Not Found', False),
    ('POST', '/api/report', 'user=krish', '405 Method Not Allowed', False),
])
def test_app(serve, method, path, query, status, cached):
    serve(FakeGitHub())
    environ = {'REQUEST_METHOD': method, 'SCRIPT_NAME': '', 'PATH_INFO': path, 'QUERY_STRING': query}
    setup_testing_defaults(environ)
    started = []
    result = validator(web.app)(environ, lambda *args: started.append(args))  # checks the rules for such apps as well
    body = b''.join(result)
    result.close()
    headers = dict(started[0][1])
    assert started[0][0] == status
    assert ('s-maxage' in headers['Cache-Control']) == cached
    assert (body == b'') if method == 'HEAD' else json.loads(body)
