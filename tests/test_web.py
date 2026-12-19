import json
from datetime import datetime, timezone
from wsgiref.util import setup_testing_defaults
from wsgiref.validate import validator

import pytest

from pr_tracker import web
from pr_tracker.github import GitHubError

from .test_status import make_pr

NOW = datetime(2026, 12, 4, 12, tzinfo=timezone.utc)
USER = {'login': 'krish', 'name': None, 'avatarUrl': 'https://avatars.example/1'}


class FakeGitHub:
    def __init__(self, user=USER, error=None):
        self._user, self._error = user, error

    def user(self, login):
        if self._error:
            raise self._error
        return self._user

    def merged(self, login, limit):
        return [{'repository': {'nameWithOwner': 'a/one'}, 'mergedAt': '2026-11-30T23:59:00Z'}], 512

    def open(self, login, limit):
        return [make_pr(requested=[{'login': 'ann'}, {'name': 'core'}]), make_pr(checks='FAILURE')], 2


def test_payload():
    payload = web.build_payload(FakeGitHub(), 'krish', NOW)
    assert payload['user'] == {'login': 'krish', 'name': 'krish', 'avatar': 'https://avatars.example/1'}
    assert payload['merged'] == {'total': 512, 'items': [{'repository': 'a/one', 'month': '2026-11'}]}
    assert payload['month'] == '2026-12'
    assert [(pr['waiting_on'], pr['step']) for pr in payload['open']['items']] == [
        ('you', 'failing'), ('maintainer', 'review'),
    ]
    assert payload['open']['items'][1] == {
        'repository': 'o/r', 'number': 7, 'title': 'Fix it', 'url': 'https://github.com/o/r/pull/7',
        'waiting_on': 'maintainer', 'step': 'review', 'people': ('ann',), 'teams': ('core',), 'days': 3,
    }


@pytest.mark.parametrize('login', ['', 'a b', 'krish repo:x/y', '"x"', 'a' * 40])
def test_invalid_logins_never_reach_github(monkeypatch, login):
    monkeypatch.setattr(web, 'find_token', lambda: pytest.fail('should not ask for a token'))
    assert web.respond(login)[0] == 400


@pytest.mark.parametrize('github, status', [
    (FakeGitHub(), 200),
    (FakeGitHub(user=None), 404),
    (FakeGitHub(error=GitHubError('secret detail', 'RATE_LIMITED')), 503),
    (FakeGitHub(error=GitHubError('secret detail')), 502),
])
def test_status_codes_without_details(monkeypatch, github, status):
    monkeypatch.setattr(web, 'find_token', lambda: 'token')
    monkeypatch.setattr(web, 'GitHub', lambda token: github)
    code, payload = web.respond('krish')
    assert code == status
    assert 'secret' not in str(payload)


def test_missing_token(monkeypatch):
    def find_token():
        raise GitHubError('No GitHub token found.', 'NO_TOKEN')

    monkeypatch.setattr(web, 'find_token', find_token)
    code, payload = web.respond('krish')
    assert code == 500
    assert 'GITHUB_TOKEN' in payload['error']


@pytest.mark.parametrize('method, path, query, status, cached', [
    ('GET', '/api/report', 'user=%20krish%20', '200 OK', True),
    ('HEAD', '/api/report', 'user=krish', '200 OK', True),
    ('GET', '/api/report', '', '400 Bad Request', False),
    ('GET', '/api/other', 'user=krish', '404 Not Found', False),
    ('POST', '/api/report', 'user=krish', '405 Method Not Allowed', False),
])
def test_app(monkeypatch, method, path, query, status, cached):
    monkeypatch.setattr(web, 'find_token', lambda: 'token')
    monkeypatch.setattr(web, 'GitHub', lambda token: FakeGitHub())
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
