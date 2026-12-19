import json
from datetime import datetime, timezone

from pr_tracker.report import to_json, to_markdown, to_text
from pr_tracker.status import Status

NOW = datetime(2026, 12, 10, tzinfo=timezone.utc)
MERGED = [{'repository': {'nameWithOwner': name}} for name in ('b/two', 'a/one', 'b/two')]


def make_status(number, waiting_on, day):
    return Status('o/r', number, f'PR {number}', f'https://github.com/o/r/pull/{number}', 'pass', waiting_on,
                  'review', datetime(2026, 12, day, tzinfo=timezone.utc))


OPEN = [make_status(1, 'maintainer', 8), make_status(2, 'maintainer', 1), make_status(3, 'you', 9)]


def test_text_lists_own_work_first_and_then_the_longest_wait():
    text = to_text(MERGED, OPEN, NOW)
    assert text.startswith('Merged: 3\n    2  b/two\n    1  a/one\n')
    assert [text.index(f'o/r#{number}') for number in (3, 2, 1)] == sorted(text.index(f'o/r#{n}') for n in (1, 2, 3))


def test_text_without_open_pull_requests():
    assert to_text([], [], NOW) == 'Merged: 0\n\nOpen: 0'


def test_markdown_links_each_pull_request():
    markdown = to_markdown(MERGED, OPEN, NOW)
    assert '| b/two | 2 |' in markdown
    assert '| [o/r#3](https://github.com/o/r/pull/3) | pass | you | review | 1 |' in markdown


def test_json():
    data = json.loads(to_json(MERGED, OPEN, NOW))
    assert data['merged'] == {'total': 3, 'by_repository': {'b/two': 2, 'a/one': 1}}
    assert [pr['number'] for pr in data['open']] == [3, 2, 1]
    assert data['open'][0]['days'] == 1
