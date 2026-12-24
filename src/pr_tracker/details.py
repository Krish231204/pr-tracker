"""What the web page shows about one pull request or one repository."""

from collections import Counter
from collections.abc import Iterator
from datetime import datetime
from statistics import median
from typing import Any

from .rules import OPEN_LIMITS, find_checklist, find_links, find_rules, pick_template
from .status import get_status, is_failing, parse_time, wait_for_place

OUTSIDERS = {'CONTRIBUTOR', 'FIRST_TIME_CONTRIBUTOR', 'FIRST_TIMER', 'NONE'}
SNIPPET = 220


def person(author: dict[str, Any] | None) -> dict[str, Any]:
    """Describe the author of something. GitHub returns nothing for deleted accounts."""
    if author is None:
        return {'login': 'ghost', 'avatar': '', 'bot': False}
    return {'login': author['login'], 'avatar': author['avatarUrl'], 'bot': author['__typename'] == 'Bot'}


def describe_checks(checks: list[dict[str, Any]]) -> dict[str, Any]:
    """Count the checks and list those that need attention."""
    named = [{
        'name': check.get('name') or check.get('context'),
        'url': check.get('detailsUrl') or check.get('targetUrl'),
        'required': check['isRequired'],
        'failing': is_failing(check),
        'running': check.get('status', 'COMPLETED') != 'COMPLETED' or check.get('state') in {'PENDING', 'EXPECTED'},
        'passed': (check.get('conclusion') or check.get('state')) == 'SUCCESS',
    } for check in checks]
    return {
        'passed': sum(check['passed'] for check in named),
        'failing': [{key: check[key] for key in ('name', 'url', 'required')} for check in named if check['failing']],
        'running': [check['name'] for check in named if check['running']],
    }


def activity(pull: dict[str, Any], me: str) -> Iterator[dict[str, Any]]:
    """Yield the latest words of other people on an open pull request."""
    remarks = [('comment', comment, comment['createdAt']) for comment in pull['latestComments']['nodes']]
    for review in pull['latestReviews']['nodes']:
        if review['submittedAt'] and (review['bodyText'] or review['state'] in {'APPROVED', 'CHANGES_REQUESTED'}):
            remarks.append((review['state'].lower(), review, review['submittedAt']))
    for thread in pull['latestThreads']['nodes']:
        remarks += [('code', comment, comment['createdAt']) for comment in thread['comments']['nodes']]
    for kind, remark, at in remarks:
        author = person(remark['author'])
        if author['bot'] or author['login'].lower() == me.lower():
            continue
        text = ' '.join(remark['bodyText'].split())
        yield {
            'kind': kind, 'at': at, 'author': author, 'url': remark['url'],
            'text': text if len(text) <= SNIPPET else text[:SNIPPET].rsplit(' ', 1)[0] + '…',
            'repository': pull['repository']['nameWithOwner'], 'number': pull['number'], 'title': pull['title'],
        }


def _timeline(pull: dict[str, Any]) -> list[dict[str, Any]]:
    items = [{'kind': 'comment', 'at': comment['createdAt'], 'author': person(comment['author']),
              'url': comment['url'], 'html': comment['bodyHTML']} for comment in pull['conversation']['nodes']]
    for review in pull['reviewed']['nodes']:
        # without a text or a decision, a review only holds the comments on the code, which are shown as threads
        if review['submittedAt'] and (review['bodyHTML'] or review['state'] in {'APPROVED', 'CHANGES_REQUESTED'}):
            items.append({'kind': review['state'].lower(), 'at': review['submittedAt'],
                          'author': person(review['author']), 'url': review['url'], 'html': review['bodyHTML']})
    for thread in pull['threads']['nodes']:
        comments = [{'at': comment['createdAt'], 'author': person(comment['author']), 'html': comment['bodyHTML']}
                    for comment in thread['comments']['nodes']]
        if comments:
            items.append({'kind': 'thread', 'at': comments[-1]['at'], 'author': comments[0]['author'],
                          'url': thread['comments']['nodes'][0]['url'], 'path': thread['path'], 'line': thread['line'],
                          'resolved': thread['isResolved'], 'comments': comments})
    items += [{'kind': 'commit', 'at': node['commit']['committedDate'], 'url': node['commit']['url'],
               'text': node['commit']['messageHeadline']} for node in pull['pushed']['nodes']]
    if pull['mergedAt']:
        items.append({'kind': 'merged', 'at': pull['mergedAt'], 'author': person(pull['mergedBy']), 'url': pull['url']})
    elif pull['closedAt']:
        items.append({'kind': 'closed', 'at': pull['closedAt'], 'url': pull['url']})
    return sorted(items, key=lambda item: parse_time(item['at']), reverse=True)


def describe_pull(pull: dict[str, Any], checks: list[dict[str, Any]], ready: int, now: datetime) -> dict[str, Any]:
    """Collect what the page of a pull request shows. ``ready`` counts the author's open ones that are not drafts."""
    author = person(pull['author'])
    limit = OPEN_LIMITS.get(pull['repository']['nameWithOwner'].lower())
    status = wait_for_place(get_status({**pull, 'checks': checks}, author['login']), ready, limit)
    return {
        'repository': pull['repository']['nameWithOwner'],
        'avatar': pull['repository']['owner']['avatarUrl'],
        'number': pull['number'],
        'title': pull['title'],
        'url': pull['url'],
        'state': 'draft' if pull['state'] == 'OPEN' and pull['isDraft'] else pull['state'].lower(),
        'author': author,
        'created': pull['createdAt'],
        'updated': pull['updatedAt'],
        'status': status.to_dict(now) if pull['state'] == 'OPEN' else None,
        'checks': {**describe_checks(checks), 'state': status.checks},
        'description': pull['bodyHTML'],
        'limit': limit,
        'milestone': pull['milestone'],
        'issues': [{'repository': issue['repository']['nameWithOwner'], 'number': issue['number'], 'title': issue['title']}
                   for issue in pull['closingIssuesReferences']['nodes']],
        'timeline': _timeline(pull),
        'changes': {'files': pull['changedFiles'], 'additions': pull['additions'], 'deletions': pull['deletions'],
                    'items': pull['files']['nodes']},
    }


def describe_repository(repository: dict[str, Any]) -> dict[str, Any]:
    """Collect what the page of a repository shows."""
    guide = repository['contributingGuidelines']
    template = pick_template(repository['pullRequestTemplates'])
    merged = repository['mergedPulls']['nodes']
    outside = [pull for pull in merged if pull['author'] and pull['author']['__typename'] == 'User'
               and pull['authorAssociation'] in OUTSIDERS]
    days = [(parse_time(pull['mergedAt']) - parse_time(pull['createdAt'])).total_seconds() / 86400 for pull in outside]
    mergers = {pull['mergedBy']['login']: person(pull['mergedBy']) for pull in merged if pull['mergedBy']}
    counts = Counter(pull['mergedBy']['login'] for pull in merged if pull['mergedBy'])
    by_bots = sum(count for login, count in counts.items() if mergers[login]['bot'])
    return {
        'name': repository['nameWithOwner'],
        'url': repository['url'],
        'avatar': repository['owner']['avatarUrl'],
        'description': repository['description'] or '',
        'language': (repository['primaryLanguage'] or {}).get('name'),
        'stars': repository['stargazerCount'],
        'discussions': repository['hasDiscussionsEnabled'],
        'guide': guide and {'url': guide['url'], 'links': find_links(guide['body'])},
        'checklist': find_checklist(template),
        'rules': find_rules(guide['body'] if guide else '', template),
        'limit': OPEN_LIMITS.get(repository['nameWithOwner'].lower()),
        'security': repository['securityPolicyUrl'] if repository['isSecurityPolicyEnabled'] else None,
        'conduct': (repository['codeOfConduct'] or {}).get('url'),
        'pace': {
            'sample': len(merged),
            'outside': len(outside),
            'days': round(median(days), 1) if days else None,
            'by_bots': 2 * by_bots > len(merged),
            'mergers': [{**mergers[login], 'count': count} for login, count in counts.most_common()
                        if not mergers[login]['bot']][:4],
        },
        'open': {
            'total': repository['openPulls']['totalCount'],
            'items': [{'number': pull['number'], 'title': pull['title'], 'url': pull['url'], 'draft': pull['isDraft'],
                       'updated': pull['updatedAt'], 'author': person(pull['author'])}
                      for pull in repository['openPulls']['nodes']],
        },
        'milestones': [{'title': milestone['title'], 'url': milestone['url'], 'due': milestone['dueOn'],
                        'percent': round(milestone['progressPercentage'])}
                       for milestone in repository['milestones']['nodes']],
        'release': repository['latestRelease'],
        'starters': {'total': repository['starters']['totalCount'], 'items': repository['starters']['nodes']},
    }
