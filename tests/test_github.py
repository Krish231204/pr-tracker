import io
import json
import subprocess
import urllib.error

import pytest

from pr_tracker import cli, github
from pr_tracker.github import GitHub, GitHubError, find_token


@pytest.fixture
def answers(monkeypatch):
    """Replace the network: each request takes the next answer, and the requests are recorded."""
    queue, requests = [], []

    def urlopen(request, timeout):
        requests.append(request)
        answer = queue.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return io.BytesIO(json.dumps(answer).encode())

    monkeypatch.setattr(github.urllib.request, 'urlopen', urlopen)
    return queue, requests


def page(nodes, cursor=None):
    return {'data': {'search': {'nodes': nodes, 'issueCount': 250,
                                'pageInfo': {'hasNextPage': bool(cursor), 'endCursor': cursor}}}}


def test_search_reads_every_page(answers):
    queue, requests = answers
    queue += [page([{'number': 1}], cursor='abc'), page([{'number': 2}, {}])]
    assert GitHub('secret').merged('krish') == ([{'number': 1}, {'number': 2}], 250)
    sent = [json.loads(request.data)['variables'] for request in requests]
    assert sent == [{'q': 'is:pr is:merged author:krish -user:krish sort:created-desc', 'after': None},
                    {'q': 'is:pr is:merged author:krish -user:krish sort:created-desc', 'after': 'abc'}]


def test_search_stops_at_the_limit(answers):
    queue, requests = answers
    queue += [page([{'number': 1}, {'number': 2}], cursor='abc'), page([{'number': 3}, {'number': 4}], cursor='def')]
    assert GitHub('secret').open('krish', limit=3) == ([{'number': 1}, {'number': 2}, {'number': 3}], 250)
    assert len(requests) == 2


def test_unknown_user(answers):
    answers[0].append({'data': {'user': None}, 'errors': [{'type': 'NOT_FOUND', 'message': 'Could not resolve'}]})
    assert GitHub('secret').user('nobody') is None


@pytest.mark.parametrize('answer, message', [
    ({'errors': [{'message': 'Something broke'}]}, 'Something broke'),
    (urllib.error.HTTPError('url', 401, 'Unauthorized', {}, None), 'rejected the token'),
    (urllib.error.HTTPError('url', 502, 'Bad Gateway', {}, None), 'HTTP 502'),
    (urllib.error.URLError('no route'), 'Could not reach GitHub: no route'),
])
def test_failures_are_reported_without_the_token(answers, monkeypatch, capsys, answer, message):
    answers[0].append(answer)
    monkeypatch.setenv('GITHUB_TOKEN', 'secret')
    assert cli.main([]) == 1
    error = capsys.readouterr().err
    assert message in error
    assert 'secret' not in error


def test_token_comes_from_the_environment_first(monkeypatch):
    monkeypatch.setenv('GITHUB_TOKEN', ' from-env ')
    assert find_token() == 'from-env'


def test_token_falls_back_to_the_github_cli(monkeypatch):
    monkeypatch.delenv('GITHUB_TOKEN', raising=False)
    monkeypatch.delenv('GH_TOKEN', raising=False)
    monkeypatch.setattr(subprocess, 'run', lambda *args, **_: subprocess.CompletedProcess(args, 0, stdout='from-gh\n'))
    assert find_token() == 'from-gh'


def test_missing_token(monkeypatch):
    def run(*_args, **_kwargs):
        raise FileNotFoundError('gh')

    monkeypatch.delenv('GITHUB_TOKEN', raising=False)
    monkeypatch.delenv('GH_TOKEN', raising=False)
    monkeypatch.setattr(subprocess, 'run', run)
    with pytest.raises(GitHubError, match='No GitHub token found'):
        find_token()


def test_excluded_repositories_are_left_out(answers, monkeypatch, capsys):
    prs = [{'repository': {'nameWithOwner': name}} for name in ('a/one', 'b/two')]
    answers[0].extend([{'data': {'viewer': {'login': 'krish'}}}, page(prs), page([])])
    monkeypatch.setenv('GITHUB_TOKEN', 'secret')
    assert cli.main(['--exclude', 'A/One', '--format', 'json']) == 0
    assert json.loads(capsys.readouterr().out)['merged'] == {'total': 1, 'by_repository': {'b/two': 1}}
