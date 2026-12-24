import io
import json
import subprocess
import urllib.error

import pytest

from pr_tracker import cli, github
from pr_tracker.github import GitHub, GitHubError, find_token

from .test_status import make_pr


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
    assert GitHub('secret').merged('krish', limit=3) == ([{'number': 1}, {'number': 2}, {'number': 3}], 250)
    assert len(requests) == 2


def test_failing_checks_are_read_from_every_page(answers):
    def checks(names, cursor=None):
        return {'data': {'repository': {'pullRequest': {'commits': {'nodes': [{'commit': {'statusCheckRollup': {'contexts': {
            'nodes': [{'name': name} for name in names],
            'pageInfo': {'hasNextPage': bool(cursor), 'endCursor': cursor},
        }}}}]}}}}}

    queue, requests = answers
    queue += [page([make_pr(checks='FAILURE')]), checks(['lint'], cursor='abc'), checks(['tests'])]
    pulls, _ = GitHub('secret').open('krish')
    assert pulls[0]['checks'] == [{'name': 'lint'}, {'name': 'tests'}]
    assert json.loads(requests[2].data)['variables'] == {'owner': 'o', 'name': 'r', 'number': 7, 'after': 'abc'}


def test_passing_checks_are_not_read(answers):
    queue, requests = answers
    queue.append(page([make_pr(), make_pr(checks=None)]))
    assert [pull['checks'] for pull in GitHub('secret').open('krish')[0]] == [[], []]
    assert len(requests) == 1


def test_private_repositories_stay_private(answers):
    queue, requests = answers
    private = {'data': {'repository': {'isPrivate': True, 'pullRequest': {'title': 'Secret'}, 'pullRequestTemplates': []}}}
    queue += [page([]), private, private, private]
    web = GitHub('secret', public_only=True)
    web.merged('krish')
    assert json.loads(requests[0].data)['variables']['q'].endswith(' is:public')
    assert web.pull('o/r', 7) is None
    assert web.repository('o/r') is None


def test_links_to_private_repositories_stay_private(answers):
    queue, _ = answers
    links = {'nodes': [{'number': 1, 'repository': {'isPrivate': True}}, {'number': 2, 'repository': {'isPrivate': False}}]}
    issue = {'closedByPullRequestsReferences': links}
    queue += [page([issue]), {'data': {'repository': {'isPrivate': False, 'issue': issue}}},
              {'data': {'repository': {'isPrivate': False, 'pullRequest': {'closingIssuesReferences': links}}}}]
    github = GitHub('secret', public_only=True)
    listed = [github.issues('krish', 'open', 25)[0][0]['closedByPullRequestsReferences'],
              github.issue('o/r', 5)['closedByPullRequestsReferences'], github.pull('o/r', 7)['closingIssuesReferences']]
    assert [[node['number'] for node in found['nodes']] for found in listed] == [[2], [2], [2]]


def test_counts_leave_out_private_work(answers):
    queue, requests = answers
    queue.append({'data': {'user': {'isDeveloperProgramMember': False}, 'own': {'issueCount': 9}, 'open': {'issueCount': 7}}})
    assert GitHub('secret', public_only=True).counts('krish') == {'isDeveloperProgramMember': False, 'own': 9, 'open': 7}
    sent = json.loads(requests[0].data)['variables']
    assert sent == {'login': 'krish', 'own': 'is:pr is:merged author:krish user:krish is:public',
                    'open': 'is:pr is:open author:krish is:public'}


def test_missing_repository(answers):
    answers[0].append({'data': {'repository': None}, 'errors': [{'type': 'NOT_FOUND', 'message': 'Could not resolve'}]})
    assert GitHub('secret').pull('o/r', 7) is None


def test_a_hiccup_at_github_is_tried_once_more(answers):
    queue, requests = answers
    hiccup = {'errors': [{'message': 'Something went wrong while executing your query. Please include `1`.'}]}
    queue += [hiccup, {'data': {'viewer': {'login': 'krish'}}}, hiccup, hiccup]
    github = GitHub('secret')
    assert github.viewer() == 'krish'
    with pytest.raises(GitHubError, match='Something went wrong'):
        github.viewer()
    assert len(requests) == 4


def test_unreachable_profile_page(answers):
    answers[0].append(urllib.error.HTTPError('url', 429, 'Too Many Requests', {}, None))
    assert GitHub('secret').profile_page('krish') is None
    assert answers[1][0].get_header('Authorization') is None  # github.com does not get the token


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


def test_open_pull_requests_in_the_terminal(answers, monkeypatch, capsys):
    drafts = [make_pr(draft=True), make_pr(), make_pr()]
    for pull in drafts:
        pull['repository']['nameWithOwner'] = 'PrefectHQ/prefect'
    answers[0].extend([page([]), page([*drafts, make_pr(mergeable='CONFLICTING')])])
    monkeypatch.setenv('GITHUB_TOKEN', 'secret')
    assert cli.main(['--user', 'krish', '--format', 'json']) == 0
    assert [(pull['repository'], pull['next_step']) for pull in json.loads(capsys.readouterr().out)['open']] == [
        ('o/r', 'resolve the merge conflict'), ('PrefectHQ/prefect', 'merge or close another one first'),
        ('PrefectHQ/prefect', 'review'), ('PrefectHQ/prefect', 'review'),
    ]
