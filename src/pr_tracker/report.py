"""Turn the results into text, Markdown or JSON."""

import json
from collections import Counter
from collections.abc import Sequence
from datetime import datetime
from typing import Any

from .status import Status

HEADERS = ('Pull request', 'Checks', 'Waiting on', 'Next step', 'Days')
ORDER = {'you': 0, 'CI': 1, 'maintainer': 2}


def sort_open(statuses: Sequence[Status]) -> list[Status]:
    """Put your own work first, then the ones that have waited longest."""
    return sorted(statuses, key=lambda status: (ORDER[status.waiting_on], status.since))


def count_by_repo(merged: Sequence[dict[str, Any]]) -> list[tuple[str, int]]:
    """Count the merged pull requests per repository, largest first."""
    counts = Counter(pr['repository']['nameWithOwner'] for pr in merged)
    return sorted(counts.items(), key=lambda item: (-item[1], item[0]))


def _rows(statuses: Sequence[Status], now: datetime) -> list[tuple[str, ...]]:
    return [(f'{s.repo}#{s.number}', s.checks, s.waiting_on, s.action, str(s.days(now))) for s in statuses]


def to_text(merged: Sequence[dict[str, Any]], statuses: Sequence[Status], now: datetime) -> str:
    """Format the report for a terminal."""
    lines = [f'Merged: {len(merged)}']
    lines += [f'  {count:>3}  {repo}' for repo, count in count_by_repo(merged)]
    lines += ['', f'Open: {len(statuses)}']
    if statuses:
        rows = [HEADERS, *_rows(sort_open(statuses), now)]
        widths = [max(len(row[i]) for row in rows) for i in range(len(HEADERS))]
        rows.insert(1, tuple('-' * width for width in widths))
        for row in rows:
            cells = [cell.ljust(width) for cell, width in zip(row, widths, strict=True)]
            lines.append('  ' + '  '.join(cells).rstrip())
    return '\n'.join(lines)


def to_markdown(merged: Sequence[dict[str, Any]], statuses: Sequence[Status], now: datetime) -> str:
    """Format the report as Markdown tables."""
    lines = [f'**Merged: {len(merged)}**', '', '| Repository | Merged |', '|---|---|']
    lines += [f'| {repo} | {count} |' for repo, count in count_by_repo(merged)]
    lines += ['', f'**Open: {len(statuses)}**']
    if statuses:
        ordered = sort_open(statuses)
        lines += ['', f'| {" | ".join(HEADERS)} |', '|---|---|---|---|---|']
        for status, row in zip(ordered, _rows(ordered, now), strict=True):
            lines.append(f'| [{row[0]}]({status.url}) | {" | ".join(row[1:])} |')
    return '\n'.join(lines)


def to_json(merged: Sequence[dict[str, Any]], statuses: Sequence[Status], now: datetime) -> str:
    """Format the report as JSON for other programs."""
    return json.dumps({
        'merged': {'total': len(merged), 'by_repository': dict(count_by_repo(merged))},
        'open': [
            {
                'repository': s.repo,
                'number': s.number,
                'title': s.title,
                'url': s.url,
                'checks': s.checks,
                'waiting_on': s.waiting_on,
                'next_step': s.action,
                'since': s.since.isoformat(),
                'days': s.days(now),
            }
            for s in sort_open(statuses)
        ],
    }, indent=2)
