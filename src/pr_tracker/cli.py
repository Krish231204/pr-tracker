"""The command line."""

import argparse
import sys
from collections.abc import Sequence
from datetime import datetime, timezone
from typing import Any

from .github import GitHub, GitHubError, find_token
from .report import to_json, to_markdown, to_text
from .status import get_statuses

FORMATS = {'text': to_text, 'markdown': to_markdown, 'json': to_json}


def parse_args(argv: Sequence[str] | None) -> argparse.Namespace:
    """Read the command-line options."""
    parser = argparse.ArgumentParser(
        prog='pr-tracker',
        description="Show your pull requests in other people's repositories and who each one is waiting on.",
    )
    parser.add_argument('--user', help='GitHub login to look up (default: the owner of the token)')
    parser.add_argument('--exclude', action='append', default=[], metavar='OWNER/REPO',
                        help='leave out a repository; can be given more than once')
    parser.add_argument('--format', choices=FORMATS, default='text', help='output format (default: text)')
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> int:
    """Run the tool and return the exit code."""
    args = parse_args(argv)
    excluded = {repo.lower() for repo in args.exclude}

    def keep(pr: dict[str, Any]) -> bool:
        return pr['repository']['nameWithOwner'].lower() not in excluded

    try:
        github = GitHub(find_token())
        login = args.user or github.viewer()
        merged = [pr for pr in github.merged(login)[0] if keep(pr)]
        statuses = get_statuses([pr for pr in github.open(login)[0] if keep(pr)], login)
    except GitHubError as e:
        print(f'pr-tracker: {e}', file=sys.stderr)
        return 1
    print(FORMATS[args.format](merged, statuses, datetime.now(timezone.utc)))
    return 0
