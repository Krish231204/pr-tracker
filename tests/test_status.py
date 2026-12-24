from datetime import datetime, timezone

import pytest

from pr_tracker.status import get_status, wait_for_place

ME = 'krish'


def person(login):
    return {'__typename': 'User', 'login': login}


def bot(login):
    return {'__typename': 'Bot', 'login': login}


def comment(author, day):
    return {'createdAt': f'2026-12-{day:02}T12:00:00Z', 'author': author}


def review(author, day, state):
    return {'submittedAt': f'2026-12-{day:02}T12:00:00Z', 'state': state, 'author': author}


def make_pr(*, checks='SUCCESS', suites=('SUCCESS',), comments=(), reviews=(), threads=(), requested=(),
            mergeable='MERGEABLE', decision=None, draft=False, committer=ME, commit_day=1):
    """Build an open pull request as GitHub returns it, created and last pushed on 1 December."""
    return {
        'number': 7,
        'title': 'Fix it',
        'url': 'https://github.com/o/r/pull/7',
        'isDraft': draft,
        'createdAt': '2026-12-01T12:00:00Z',
        'updatedAt': '2026-12-01T12:00:00Z',
        'mergeable': mergeable,
        'reviewDecision': decision,
        'repository': {'nameWithOwner': 'o/r', 'hasDiscussionsEnabled': True,
                       'owner': {'avatarUrl': 'https://avatars.example/o'}},
        'reviewRequests': {'nodes': [{'requestedReviewer': reviewer} for reviewer in requested]},
        'reviews': {'nodes': list(reviews)},
        'comments': {'nodes': list(comments)},
        'reviewThreads': {'nodes': [{'comments': {'nodes': list(thread)}} for thread in threads]},
        'commits': {'nodes': [{'commit': {
            'committedDate': f'2026-12-{commit_day:02}T12:00:00Z',
            'author': {'user': {'login': committer} if committer else None},
            'statusCheckRollup': {'state': checks} if checks else None,
            'checkSuites': {'nodes': [{'conclusion': conclusion} for conclusion in suites]},
        }}]},
    }


@pytest.mark.parametrize('pr, waiting_on, action', [
    (make_pr(), 'maintainer', 'review'),
    (make_pr(requested=[{'login': 'ann'}, {'name': 'core'}, None]), 'maintainer', 'review (ann, core)'),
    (make_pr(mergeable='CONFLICTING', checks='FAILURE'), 'you', 'resolve the merge conflict'),
    (make_pr(checks='FAILURE'), 'you', 'fix the failing checks'),
    (make_pr(checks='ERROR'), 'you', 'fix the failing checks'),
    (make_pr(draft=True), 'you', 'mark it ready for review'),
    (make_pr(checks='PENDING'), 'CI', 'finish the checks'),
    (make_pr(decision='APPROVED', reviews=[review(person('ann'), 2, 'APPROVED')]), 'maintainer', 'merge it'),
    (make_pr(reviews=[review(person('ann'), 2, 'APPROVED')]), 'maintainer', 'merge it'),
])
def test_next_step(pr, waiting_on, action):
    status = get_status(pr, ME)
    assert (status.waiting_on, status.action) == (waiting_on, action)


@pytest.mark.parametrize('activity', [
    {'comments': [comment(person('ann'), 3)]},
    {'reviews': [review(person('ann'), 3, 'CHANGES_REQUESTED')]},
    {'threads': [[comment(person('ann'), 3)]]},
])
def test_new_feedback_is_waiting_on_you(activity):
    status = get_status(make_pr(**activity), ME)
    assert (status.waiting_on, status.action) == ('you', 'answer ann')
    assert status.since == datetime(2026, 12, 3, 12, tzinfo=timezone.utc)


@pytest.mark.parametrize('answer', [
    {'comments': [comment(person(ME), 4)]},
    {'comments': [comment(person('Krish'), 4)]},
    {'threads': [[comment(person(ME), 4)]]},
    {'commit_day': 4},
])
def test_answered_feedback_is_waiting_on_the_reviewer(answer):
    pr = make_pr(reviews=[review(person('ann'), 3, 'CHANGES_REQUESTED')], **answer)
    status = get_status(pr, ME)
    assert (status.waiting_on, status.action) == ('maintainer', 'review again (ann)')
    assert status.since == datetime(2026, 12, 4, 12, tzinfo=timezone.utc)


@pytest.mark.parametrize('committer', ['ann', None])
def test_a_push_by_someone_else_does_not_answer_feedback(committer):
    pr = make_pr(comments=[comment(person('ann'), 3)], committer=committer, commit_day=4)
    assert get_status(pr, ME).action == 'answer ann'


def test_a_question_after_an_approval_still_needs_an_answer():
    pr = make_pr(decision='APPROVED', reviews=[review(person('ann'), 2, 'APPROVED')],
                 comments=[comment(person('bob'), 3)])
    assert get_status(pr, ME).action == 'answer bob'


def test_bots_and_deleted_accounts_are_ignored():
    pr = make_pr(comments=[comment(bot('codecov'), 5), comment(None, 6)],
                 reviews=[review(bot('coderabbitai'), 5, 'COMMENTED')])
    status = get_status(pr, ME)
    assert (status.waiting_on, status.action) == ('maintainer', 'review')
    assert status.since == datetime(2026, 12, 1, 12, tzinfo=timezone.utc)


def test_workflows_that_need_approval_are_not_reported_as_passing():
    status = get_status(make_pr(checks='SUCCESS', suites=('SUCCESS', 'ACTION_REQUIRED')), ME)
    assert (status.checks, status.waiting_on, status.action) == ('needs approval', 'maintainer', 'approve the CI run')


def test_no_checks():
    assert get_status(make_pr(checks=None, suites=()), ME).checks == 'none'


def test_days():
    status = get_status(make_pr(), ME)
    assert status.days(datetime(2026, 12, 4, 11, tzinfo=timezone.utc)) == 2
    assert status.days(datetime(2026, 11, 30, tzinfo=timezone.utc)) == 0


def check(name, conclusion, *, required=False):
    return {'name': name, 'conclusion': conclusion, 'isRequired': required}


@pytest.mark.parametrize('checks, waiting_on, failing', [
    ([check('tests', 'SUCCESS'), check('speed', 'FAILURE')], 'you', ('speed',)),  # nobody says that it is optional
    ([check('tests', 'SUCCESS', required=True), check('speed', 'FAILURE')], 'maintainer', ('speed',)),
    ([check('tests', 'FAILURE', required=True), check('speed', 'FAILURE')], 'you', ('tests', 'speed')),
    ([{'context': 'ci/old', 'state': 'ERROR', 'isRequired': False}], 'you', ('ci/old',)),
])
def test_only_required_checks_hold_up_a_repository_that_names_them(checks, waiting_on, failing):
    status = get_status({**make_pr(checks='FAILURE'), 'checks': checks}, ME)
    assert (status.waiting_on, status.failing) == (waiting_on, failing)


@pytest.mark.parametrize('pr, ready, limit, step', [
    (make_pr(draft=True), 2, 2, 'place'),
    (make_pr(draft=True), 1, 2, 'draft'),
    (make_pr(draft=True), 9, None, 'draft'),
    (make_pr(), 2, 2, 'review'),
])
def test_drafts_wait_for_a_free_place(pr, ready, limit, step):
    assert wait_for_place(get_status(pr, ME), ready, limit).step == step
