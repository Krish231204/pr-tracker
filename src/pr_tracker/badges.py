"""The achievements on a GitHub profile, and how far away the next ones are."""

import re
from collections.abc import Sequence
from dataclasses import dataclass
from html.parser import HTMLParser
from typing import Any

ASSETS = 'https://github.githubassets.com/assets/'


@dataclass(frozen=True)
class Badge:
    """An achievement that can still be earned."""
    key: str  # the name GitHub uses in its addresses
    name: str
    image: str
    # GitHub does not publish these numbers. They are the ones that people have worked out.
    tiers: tuple[int, ...] = (1,)


BADGES = (
    Badge('pull-shark', 'Pull Shark', 'pull-shark-default-498c279a747d.png', (2, 16, 128, 1024)),
    Badge('pair-extraordinaire', 'Pair Extraordinaire', 'pair-extraordinaire-default-579438a20e01.png', (1, 10, 24, 48)),
    Badge('galaxy-brain', 'Galaxy Brain', 'galaxy-brain-default-847262c21056.png', (2, 8, 16, 32)),
    Badge('starstruck', 'Starstruck', 'starstruck-default-b6610abad518.png', (16, 128, 512, 4096)),
    Badge('quickdraw', 'Quickdraw', 'quickdraw-default-39c6aec8ff89.png'),
    Badge('yolo', 'YOLO', 'yolo-default-be0bbff04951.png'),
    Badge('public-sponsor', 'Public Sponsor', 'public-sponsor-default-9fa68986b057.png'),
)


class _ProfileParser(HTMLParser):
    """Collect the achievements in the sidebar of a profile page."""

    def __init__(self) -> None:
        super().__init__()
        self.found: dict[str, dict[str, Any]] = {}
        self._key = ''
        self._in_label = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        values = {name: value or '' for name, value in attrs}
        if tag == 'a':
            match = re.search(r'[?&]achievement=([a-z0-9-]+)', values.get('href', ''))
            self._key = match.group(1) if match else ''
        elif tag == 'img' and self._key and values.get('alt', '').startswith('Achievement: '):
            image = values.get('src', '')
            self.found.setdefault(self._key, {
                'name': values['alt'].removeprefix('Achievement: '),
                'image': image if image.startswith(ASSETS) else '',
                'tier': 1,
            })
        elif tag == 'span':
            self._in_label = 'achievement-tier-label' in values.get('class', '')

    def handle_data(self, data: str) -> None:
        if self._in_label and self._key in self.found and (match := re.fullmatch(r'x(\d+)', data.strip())):
            self.found[self._key]['tier'] = int(match.group(1))

    def handle_endtag(self, tag: str) -> None:
        if tag == 'a':
            self._key = ''
        self._in_label = False


def parse_profile(page: str) -> dict[str, dict[str, Any]]:
    """Return the achievements that a profile page shows, by key."""
    parser = _ProfileParser()
    parser.feed(page)
    return parser.found


def read_profile(profile: str | None, counts: dict[str, int]) -> dict[str, dict[str, Any]] | None:
    """Return the achievements on a profile page, or ``None`` if they can't be known."""
    if profile is None:
        return None
    found = parse_profile(profile)
    if not found and any(counts.get(badge.key, 0) >= badge.tiers[0] for badge in BADGES):
        return None  # there should be at least one, so this user has probably switched them off
    return found


def is_coauthored(pull: dict[str, Any], login: str) -> bool:
    """Whether a merged pull request has a commit that the user wrote together with someone."""
    commits = [node['commit'] for node in pull['commits']['nodes']]
    if pull['mergeCommit']:  # after a squash, only this one may name everybody
        commits.append(pull['mergeCommit'])
    return any(commit['authors']['totalCount'] > 1 and login.lower() in {
        author['user']['login'].lower() for author in commit['authors']['nodes'] if author['user']
    } for commit in commits)


def get_badges(earned: dict[str, dict[str, Any]] | None, counts: dict[str, int]) -> list[dict[str, Any]]:
    """Combine what the profile shows with the numbers."""
    result = [_describe(badge, earned, counts.get(badge.key)) for badge in BADGES]
    known = {badge.key for badge in BADGES}
    for key, found in (earned or {}).items():
        if key not in known:  # e.g. the Arctic Code Vault, which can't be earned any more
            result.append({'key': key, 'name': found['name'], 'image': found['image'], 'earned': True,
                           'tier': found['tier'], 'tiers': 1, 'count': None, 'least': 0, 'next': None})
    return result


def _describe(badge: Badge, earned: dict[str, dict[str, Any]] | None, count: int | None) -> dict[str, Any]:
    found = (earned or {}).get(badge.key)
    tier = found['tier'] if found else 0
    return {
        'key': badge.key,
        'name': badge.name,
        'image': (found or {}).get('image') or ASSETS + badge.image,
        'earned': None if earned is None else found is not None,
        'tier': tier,
        'tiers': len(badge.tiers),
        'count': count,  # only what is public
        'least': badge.tiers[min(tier, len(badge.tiers)) - 1] if tier else 0,  # what the badge proves; private work counts as well
        'next': _next_threshold(badge.tiers, tier, count if earned is None else None),
    }


def _next_threshold(tiers: Sequence[int], tier: int, count: int | None) -> int | None:
    if count is not None:  # without the profile, the number is all there is to go by
        return next((threshold for threshold in tiers if threshold > count), None)
    return tiers[tier] if tier < len(tiers) else None
