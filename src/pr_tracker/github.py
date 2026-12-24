"""The calls to GitHub's GraphQL API."""

import json
import os
import subprocess
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from typing import Any

API_URL = 'https://api.github.com/graphql'

VIEWER_QUERY = 'query { viewer { login } }'

USER_QUERY = 'query($login: String!) { user(login: $login) { login name databaseId avatarUrl(size: 160) } }'

MERGED_QUERY = '''
query($q: String!, $after: String) {
  search(query: $q, type: ISSUE, first: 100, after: $after) {
    issueCount
    pageInfo { hasNextPage endCursor }
    nodes {
      ... on PullRequest {
        number title url mergedAt
        mergedBy { __typename login avatarUrl(size: 80) }
        repository { nameWithOwner hasDiscussionsEnabled owner { avatarUrl(size: 80) } }
      }
    }
  }
}
'''

# everything that status.get_status needs
STATUS_FRAGMENT = '''
fragment Status on PullRequest {
  number title url isDraft createdAt updatedAt mergeable reviewDecision
  repository { nameWithOwner hasDiscussionsEnabled owner { avatarUrl(size: 80) } }
  reviewRequests(first: 10) {
    nodes { requestedReviewer { ... on User { login } ... on Team { name } } }
  }
  reviews(last: 30) { nodes { state submittedAt author { __typename login } } }
  comments(last: 30) { nodes { createdAt author { __typename login } } }
  reviewThreads(last: 30) {
    nodes { comments(last: 10) { nodes { createdAt author { __typename login } } } }
  }
  commits(last: 1) {
    nodes {
      commit {
        committedDate
        author { user { login } }
        statusCheckRollup { state }
        checkSuites(first: 50) { nodes { conclusion } }
      }
    }
  }
}
'''

OPEN_QUERY = '''
query($q: String!, $after: String) {
  search(query: $q, type: ISSUE, first: 25, after: $after) {
    issueCount
    pageInfo { hasNextPage endCursor }
    nodes {
      ... on PullRequest {
        ...Status
        latestComments: comments(last: 5) { nodes { ...Remark } }
        latestReviews: reviews(last: 5) {
          nodes { state submittedAt url bodyText author { __typename login avatarUrl(size: 80) } }
        }
        latestThreads: reviewThreads(last: 5) { nodes { comments(last: 3) { nodes { ...ThreadRemark } } } }
      }
    }
  }
}
fragment Remark on IssueComment { createdAt url bodyText author { __typename login avatarUrl(size: 80) } }
fragment ThreadRemark on PullRequestReviewComment {
  createdAt url bodyText author { __typename login avatarUrl(size: 80) }
}
''' + STATUS_FRAGMENT

CHECKS_QUERY = '''
query($owner: String!, $name: String!, $number: Int!, $after: String) {
  repository(owner: $owner, name: $name) {
    pullRequest(number: $number) {
      commits(last: 1) {
        nodes {
          commit {
            statusCheckRollup {
              contexts(first: 100, after: $after) {
                pageInfo { hasNextPage endCursor }
                nodes {
                  __typename
                  ... on CheckRun {
                    name conclusion status detailsUrl isRequired(pullRequestNumber: $number)
                  }
                  ... on StatusContext {
                    context state targetUrl isRequired(pullRequestNumber: $number)
                  }
                }
              }
            }
          }
        }
      }
    }
  }
}
'''

PULL_QUERY = '''
query($owner: String!, $name: String!, $number: Int!) {
  repository(owner: $owner, name: $name) {
    isPrivate
    pullRequest(number: $number) {
      ...Status
      state mergedAt closedAt bodyHTML additions deletions changedFiles
      author { ...Person }
      mergedBy { ...Person }
      milestone { title url dueOn }
      files(first: 100) { nodes { path additions deletions } }
      closingIssuesReferences(first: 5) { nodes { number title repository { nameWithOwner isPrivate } } }
      conversation: comments(last: 50) { nodes { createdAt url bodyHTML author { ...Person } } }
      reviewed: reviews(last: 50) { nodes { state submittedAt url bodyHTML author { ...Person } } }
      threads: reviewThreads(last: 50) {
        nodes {
          isResolved path line
          comments(first: 20) { nodes { createdAt url bodyHTML author { ...Person } } }
        }
      }
      pushed: commits(last: 30) { nodes { commit { committedDate messageHeadline url } } }
    }
  }
}
fragment Person on Actor { __typename login avatarUrl(size: 80) }
''' + STATUS_FRAGMENT

# everything that issues.get_issue_status needs
ISSUE_FRAGMENT = '''
fragment IssueStatus on Issue {
  number title url state stateReason createdAt updatedAt closedAt
  repository { nameWithOwner hasDiscussionsEnabled owner { avatarUrl(size: 80) } }
  assignees(first: 5) { nodes { login } }
  comments(last: 30) { nodes { createdAt author { __typename login } } }
  closedByPullRequestsReferences(first: 5, includeClosedPrs: false) {
    nodes { number title state createdAt repository { nameWithOwner isPrivate } author { login } }
  }
  closings: timelineItems(itemTypes: [CLOSED_EVENT], last: 1) {
    nodes {
      ... on ClosedEvent {
        actor { __typename login avatarUrl(size: 80) }
        closer { ... on PullRequest { author { login } } }
      }
    }
  }
}
'''

ISSUES_QUERY = '''
query($q: String!, $after: String) {
  search(query: $q, type: ISSUE, first: 25, after: $after) {
    issueCount
    pageInfo { hasNextPage endCursor }
    nodes {
      ... on Issue {
        ...IssueStatus
        latestComments: comments(last: 5) {
          nodes { createdAt url bodyText author { __typename login avatarUrl(size: 80) } }
        }
      }
    }
  }
}
''' + ISSUE_FRAGMENT

ISSUE_QUERY = '''
query($owner: String!, $name: String!, $number: Int!) {
  repository(owner: $owner, name: $name) {
    isPrivate
    issue(number: $number) {
      ...IssueStatus
      bodyHTML
      author { ...Person }
      milestone { title url dueOn }
      labels(first: 10) { nodes { name } }
      conversation: comments(last: 50) { nodes { createdAt url bodyHTML author { ...Person } } }
    }
  }
}
fragment Person on Actor { __typename login avatarUrl(size: 80) }
''' + ISSUE_FRAGMENT

REPOSITORY_QUERY = '''
query($owner: String!, $name: String!) {
  repository(owner: $owner, name: $name) {
    nameWithOwner isPrivate url description stargazerCount hasDiscussionsEnabled
    owner { avatarUrl(size: 160) }
    primaryLanguage { name }
    contributingGuidelines { url body }
    isSecurityPolicyEnabled securityPolicyUrl
    codeOfConduct { url }
    latestRelease { name tagName publishedAt url }
    milestones(states: OPEN, first: 3, orderBy: {field: UPDATED_AT, direction: DESC}) {
      nodes { title url dueOn progressPercentage }
    }
    openPulls: pullRequests(states: OPEN, first: 8, orderBy: {field: UPDATED_AT, direction: DESC}) {
      totalCount
      nodes { number title url isDraft updatedAt author { __typename login avatarUrl(size: 80) } }
    }
    mergedPulls: pullRequests(states: MERGED, first: 50, orderBy: {field: UPDATED_AT, direction: DESC}) {
      nodes {
        createdAt mergedAt authorAssociation
        author { __typename login }
        mergedBy { __typename login avatarUrl(size: 80) }
      }
    }
    starters: issues(
      states: OPEN, first: 5, labels: ["good first issue", "help wanted"],
      orderBy: {field: UPDATED_AT, direction: DESC}
    ) { totalCount nodes { number title url } }
  }
}
'''

# asked separately, because GitHub often fails to answer when it is combined with the contributing guide
TEMPLATES_QUERY = '''
query($owner: String!, $name: String!) {
  repository(owner: $owner, name: $name) { isPrivate pullRequestTemplates { filename body } }
}
'''

OPEN_COUNT_QUERY = 'query($q: String!) { search(query: $q, type: ISSUE) { issueCount } }'

COUNTS_QUERY = '''
query($login: String!, $own: String!, $open: String!) {
  own: search(query: $own, type: ISSUE) { issueCount }
  open: search(query: $open, type: ISSUE) { issueCount }
  user(login: $login) {
    isDeveloperProgramMember
    repositoryDiscussionComments(onlyAnswers: true) { totalCount }
    repositories(
      first: 1, ownerAffiliations: OWNER, isFork: false, privacy: PUBLIC,
      orderBy: {field: STARGAZERS, direction: DESC}
    ) { nodes { nameWithOwner stargazerCount } }
  }
}
'''

AUTHORS_QUERY = '''
query($q: String!, $after: String) {
  search(query: $q, type: ISSUE, first: 100, after: $after) {
    issueCount
    pageInfo { hasNextPage endCursor }
    nodes {
      ... on PullRequest {
        mergedAt
        mergeCommit { ...Authors }
        commits(last: 10) { nodes { commit { ...Authors } } }
      }
    }
  }
}
fragment Authors on Commit { authors(first: 5) { totalCount nodes { user { login } } } }
'''


class GitHubError(Exception):
    """A request to GitHub failed."""

    def __init__(self, message: str, kind: str = '') -> None:
        super().__init__(message)
        self.kind = kind  # the type GitHub gives the error, e.g. "NOT_FOUND" or "RATE_LIMITED"


def find_token() -> str:
    """Return a token from the environment, or from the GitHub CLI if it is logged in."""
    for name in ('GITHUB_TOKEN', 'GH_TOKEN'):
        if token := os.environ.get(name, '').strip():
            return token
    try:
        result = subprocess.run(['gh', 'auth', 'token'], capture_output=True, text=True, check=True, timeout=10)
    except (OSError, subprocess.SubprocessError):
        message = 'No GitHub token found. Set GITHUB_TOKEN, or log in with "gh auth login".'
        raise GitHubError(message, 'NO_TOKEN') from None
    return result.stdout.strip()


class GitHub:
    """A small client for the queries this tool needs."""

    def __init__(self, token: str, *, public_only: bool = False) -> None:
        self._token = token
        self._public_only = public_only  # a web page must not show what only the owner of the token may see

    def query(self, query: str, **variables: Any) -> dict[str, Any]:
        """Run one GraphQL query and return its data."""
        try:
            return self._send(query, variables)
        except GitHubError as e:
            if not str(e).startswith('Something went wrong while executing your query'):
                raise
            return self._send(query, variables)  # a hiccup on GitHub's side, which is usually gone the next time

    def _send(self, query: str, variables: dict[str, Any]) -> dict[str, Any]:
        request = urllib.request.Request(
            API_URL,
            data=json.dumps({'query': query, 'variables': variables}).encode(),
            headers={
                'Authorization': f'Bearer {self._token}',
                'Content-Type': 'application/json',
                'User-Agent': 'pr-tracker',
            },
        )
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                payload = json.load(response)
        except urllib.error.HTTPError as e:
            if e.code == 401:
                raise GitHubError('GitHub rejected the token. It may have expired.') from e
            raise GitHubError(f'GitHub answered with HTTP {e.code}.') from e
        except (urllib.error.URLError, TimeoutError) as e:
            raise GitHubError(f'Could not reach GitHub: {getattr(e, "reason", e)}') from e
        if payload.get('errors'):
            raise GitHubError('; '.join(error['message'] for error in payload['errors']),
                              payload['errors'][0].get('type', ''))
        return payload['data']

    def viewer(self) -> str:
        """Return the login that the token belongs to."""
        return self.query(VIEWER_QUERY)['viewer']['login']

    def user(self, login: str) -> dict[str, Any] | None:
        """Return the login, name and avatar of a user, or ``None`` if there is no such user."""
        try:
            return self.query(USER_QUERY, login=login)['user']
        except GitHubError as e:
            if e.kind == 'NOT_FOUND':
                return None
            raise

    def _search(self, query: str, q: str, limit: int | None) -> tuple[list[dict[str, Any]], int]:
        nodes: list[dict[str, Any]] = []
        after = None
        while True:
            page = self.query(query, q=q, after=after)['search']
            nodes += [node for node in page['nodes'] if node]
            if not page['pageInfo']['hasNextPage'] or (limit is not None and len(nodes) >= limit):
                return nodes[:limit], page['issueCount']
            after = page['pageInfo']['endCursor']

    def _find(self, query: str, words: str, limit: int | None, kind: str = 'pr') -> tuple[list[dict[str, Any]], int]:
        return self._search(query, f'is:{kind} {words}{" is:public" if self._public_only else ""}', limit)

    def merged(self, login: str, limit: int | None = None) -> tuple[list[dict[str, Any]], int]:
        """Return the merged pull requests in other people's repositories, newest first, and their total number."""
        return self._find(MERGED_QUERY, f'is:merged author:{login} -user:{login} sort:created-desc', limit)

    def open(self, login: str, limit: int | None = None) -> tuple[list[dict[str, Any]], int]:
        """Return the open pull requests in other people's repositories, last updated first, and their total number."""
        pulls, total = self._find(OPEN_QUERY, f'is:open author:{login} -user:{login} sort:updated-desc', limit)
        with ThreadPoolExecutor(max_workers=5) as pool:
            for pull, checks in zip(pulls, pool.map(self._checks_if_failing, pulls), strict=True):
                pull['checks'] = checks
        return pulls, total

    def issues(self, login: str, state: str, limit: int) -> tuple[list[dict[str, Any]], int]:
        """Return the issues in other people's repositories that a user opened, last updated first, and their total number."""
        issues, total = self._find(ISSUES_QUERY, f'is:{state} author:{login} -user:{login} sort:updated-desc', limit, 'issue')
        return [self._without_private(issue, 'closedByPullRequestsReferences') for issue in issues], total

    def _checks_if_failing(self, pull: dict[str, Any]) -> list[dict[str, Any]]:
        rollup = pull['commits']['nodes'][0]['commit']['statusCheckRollup']
        if rollup is None or rollup['state'] not in {'FAILURE', 'ERROR'}:
            return []
        return self.checks(pull['repository']['nameWithOwner'], pull['number'])

    def checks(self, repository: str, number: int) -> list[dict[str, Any]]:
        """Return every check of the last commit of a pull request."""
        owner, name = repository.split('/')
        nodes: list[dict[str, Any]] = []
        after = None
        while True:
            data = self.query(CHECKS_QUERY, owner=owner, name=name, number=number, after=after)
            rollup = data['repository']['pullRequest']['commits']['nodes'][0]['commit']['statusCheckRollup']
            if rollup is None:
                return nodes
            nodes += rollup['contexts']['nodes']
            if not rollup['contexts']['pageInfo']['hasNextPage']:
                return nodes
            after = rollup['contexts']['pageInfo']['endCursor']

    def pull(self, repository: str, number: int) -> dict[str, Any] | None:
        """Return one pull request with its conversation, or ``None`` if there is none that may be shown."""
        found = self._repository(PULL_QUERY, repository, number=number)
        return found and self._without_private(found['pullRequest'], 'closingIssuesReferences')

    def issue(self, repository: str, number: int) -> dict[str, Any] | None:
        """Return one issue with its conversation, or ``None`` if there is none that may be shown."""
        found = self._repository(ISSUE_QUERY, repository, number=number)
        return found and self._without_private(found['issue'], 'closedByPullRequestsReferences')

    def _without_private(self, item: dict[str, Any], links: str) -> dict[str, Any]:
        """Leave out links to private repositories, which the owner of the token can see but a visitor must not."""
        if not self._public_only:
            return item
        return {**item, links: {'nodes': [node for node in item[links]['nodes'] if not node['repository']['isPrivate']]}}

    def repository(self, repository: str) -> dict[str, Any] | None:
        """Return a repository with its rules and recent work, or ``None`` if there is none that may be shown."""
        with ThreadPoolExecutor(max_workers=2) as pool:
            found_future = pool.submit(self._repository, REPOSITORY_QUERY, repository)
            templates_future = pool.submit(self._repository, TEMPLATES_QUERY, repository)
            found, templates = found_future.result(), templates_future.result()
        return found and {**found, 'pullRequestTemplates': (templates or {}).get('pullRequestTemplates')}

    def count_ready(self, login: str, repository: str) -> int:
        """Count a user's open pull requests in a repository that are not drafts."""
        words = f'is:pr is:open draft:false author:{login} repo:{repository}'
        return self.query(OPEN_COUNT_QUERY, q=words)['search']['issueCount']

    def _repository(self, query: str, repository: str, **variables: Any) -> dict[str, Any] | None:
        owner, name = repository.split('/')
        try:
            found = self.query(query, owner=owner, name=name, **variables)['repository']
        except GitHubError as e:
            if e.kind == 'NOT_FOUND':
                return None
            raise
        return None if found is None or (self._public_only and found['isPrivate']) else found

    def counts(self, login: str) -> dict[str, Any]:
        """Return the numbers behind a user's achievements."""
        public = ' is:public' if self._public_only else ''
        data = self.query(COUNTS_QUERY, login=login, own=f'is:pr is:merged author:{login} user:{login}{public}',
                          open=f'is:pr is:open author:{login}{public}')
        return {**data['user'], 'own': data['own']['issueCount'], 'open': data['open']['issueCount']}

    def merged_anywhere(self, login: str, limit: int) -> tuple[list[dict[str, Any]], int]:
        """Return the latest merged pull requests of a user, also in own repositories, and their total number."""
        return self._find(AUTHORS_QUERY, f'is:merged author:{login} sort:created-desc', limit)

    def merged_for_others(self, login: str, limit: int) -> list[dict[str, Any]]:
        """Return the latest merged pull requests that someone else opened and the user took part in."""
        return self._find(AUTHORS_QUERY, f'is:merged involves:{login} -author:{login} sort:created-desc', limit)[0]

    def profile_page(self, login: str) -> str | None:
        """Return the public profile page, the only place that lists achievements, or ``None`` if it is not available."""
        request = urllib.request.Request(f'https://github.com/{login}', headers={'User-Agent': 'pr-tracker'})
        try:
            with urllib.request.urlopen(request, timeout=10) as response:
                return response.read().decode('utf-8', 'replace')
        except (urllib.error.URLError, TimeoutError):
            return None
