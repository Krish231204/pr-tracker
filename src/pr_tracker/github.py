"""The calls to GitHub's GraphQL API."""

import json
import os
import subprocess
import urllib.error
import urllib.request
from typing import Any

API_URL = 'https://api.github.com/graphql'

VIEWER_QUERY = 'query { viewer { login } }'

USER_QUERY = 'query($login: String!) { user(login: $login) { login name avatarUrl(size: 160) } }'

MERGED_QUERY = '''
query($q: String!, $after: String) {
  search(query: $q, type: ISSUE, first: 100, after: $after) {
    issueCount
    pageInfo { hasNextPage endCursor }
    nodes { ... on PullRequest { number title url mergedAt repository { nameWithOwner } } }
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
        number title url isDraft createdAt mergeable reviewDecision
        repository { nameWithOwner }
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
    }
  }
}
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

    def __init__(self, token: str) -> None:
        self._token = token

    def query(self, query: str, **variables: Any) -> dict[str, Any]:
        """Run one GraphQL query and return its data."""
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

    def merged(self, login: str, limit: int | None = None) -> tuple[list[dict[str, Any]], int]:
        """Return the merged pull requests in other people's repositories, newest first, and their total number."""
        return self._search(MERGED_QUERY, f'is:pr is:merged author:{login} -user:{login} sort:created-desc', limit)

    def open(self, login: str, limit: int | None = None) -> tuple[list[dict[str, Any]], int]:
        """Return the open pull requests in other people's repositories, last updated first, and their total number."""
        return self._search(OPEN_QUERY, f'is:pr is:open author:{login} -user:{login} sort:updated-desc', limit)
