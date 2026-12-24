import pytest

from pr_tracker.badges import get_badges, is_coauthored, parse_profile, read_profile

PROFILE = '''
<a href="/ana?achievement=pull-shark&amp;tab=achievements"><img src="https://github.githubassets.com/assets/pull-shark-bronze-1.png"
  alt="Achievement: Pull Shark"><span class="Label achievement-tier-label">x2</span></a>
<a href="/ana?achievement=yolo&amp;tab=achievements"><img src="https://evil.example/yolo.png" alt="Achievement: YOLO"></a>
<a href="/ana?achievement=mars-2020-contributor&amp;tab=achievements"><img
  src="https://github.githubassets.com/assets/mars-1.png" alt="Achievement: Mars 2020 Contributor"></a>
<a href="/ana?achievement=pull-shark&amp;tab=achievements"><img alt="Achievement: Pull Shark"><span
  class="achievement-tier-label">x2</span></a>
<span class="Label">x9</span>
<a href="/ana"><img alt="Achievement: Not a link to one"></a>
'''


def commit(*logins):
    return {'authors': {'totalCount': len(logins), 'nodes': [{'user': login and {'login': login}} for login in logins]}}


def merged_with(*logins, squash=(), at='2026-12-01T00:00:00Z'):
    return {'mergedAt': at, 'mergeCommit': commit(*squash) if squash else None, 'commits': {'nodes': [{'commit': commit(*logins)}]}}


@pytest.mark.parametrize('pull, counts', [
    (merged_with('ana', 'bob'), True),  # merged without a squash
    (merged_with('ana', squash=('ana', 'bob')), True),
    (merged_with('bob', 'Ana', squash=('bob',)), True),  # opened by someone else
    (merged_with('ana', None), True),  # the co-author's email belongs to no account
    (merged_with('ana'), False),
    (merged_with('bob', 'cy'), False),
])
def test_coauthored(pull, counts):
    assert is_coauthored(pull, 'ana') == counts


def test_a_badge_proves_more_than_the_public_numbers():
    sharks = [get_badges(parse_profile(PROFILE), {'pull-shark': count})[0] for count in (0, 31)]
    assert [(shark['count'], shark['least'], shark['next']) for shark in sharks] == [(0, 16, 128), (31, 16, 128)]
    assert get_badges(None, {'pull-shark': 0})[0]['least'] == 0


def test_profile_page():
    assert parse_profile(PROFILE) == {
        'pull-shark': {'name': 'Pull Shark', 'image': 'https://github.githubassets.com/assets/pull-shark-bronze-1.png', 'tier': 2},
        'yolo': {'name': 'YOLO', 'image': '', 'tier': 1},  # pictures from elsewhere are not passed on
        'mars-2020-contributor': {'name': 'Mars 2020 Contributor', 'image': 'https://github.githubassets.com/assets/mars-1.png',
                                  'tier': 1},
    }


def test_badges_combine_the_profile_and_the_numbers():
    badges = {badge['key']: badge for badge in get_badges(parse_profile(PROFILE), {'pull-shark': 31, 'starstruck': 0})}
    assert (badges['pull-shark']['earned'], badges['pull-shark']['tier'], badges['pull-shark']['next']) == (True, 2, 128)
    assert (badges['starstruck']['earned'], badges['starstruck']['count'], badges['starstruck']['next']) == (False, 0, 16)
    assert (badges['yolo']['earned'], badges['yolo']['next']) == (True, None)
    assert badges['yolo']['image'].startswith('https://github.githubassets.com/')
    assert badges['quickdraw']['next'] == 1
    assert (badges['mars-2020-contributor']['earned'], badges['mars-2020-contributor']['next']) == (True, None)


@pytest.mark.parametrize('count, following', [(0, 2), (2, 16), (31, 128), (5000, None)])
def test_without_the_profile_only_the_numbers_count(count, following):
    shark = get_badges(None, {'pull-shark': count})[0]
    assert (shark['earned'], shark['next']) == (None, following)


@pytest.mark.parametrize('profile, merged, known', [
    (None, 5, False),  # GitHub did not answer
    ('<p>Hello</p>', 0, True),  # nothing earned yet
    ('<p>Hello</p>', 5, False),  # switched off in the settings
    (PROFILE, 5, True),
])
def test_missing_achievements(profile, merged, known):
    assert (read_profile(profile, {'pull-shark': merged}) is not None) == known
