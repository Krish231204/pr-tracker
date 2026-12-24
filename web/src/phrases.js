// All sentences that depend on the data.

// People also enter @name or paste the address of a profile.
export const readName = (text) => text.trim().replace(/^@/, '').replace(/^https?:\/\/github\.com\//, '').replace(/\/$/, '');

export const plural = (count, word, words = `${word}s`) => `${count.toLocaleString('en')} ${count === 1 ? word : words}`;

export function listNames(people, teams = []) {
  const names = [...people, ...teams.map((team) => `the ${team} team`)];
  if (names.length <= 2) return names.join(' and ');
  return `${names[0]} and ${names.length - 1} others`;
}

const relative = new Intl.RelativeTimeFormat('en', { numeric: 'auto' });

export function timeAgo(value) {
  const minutes = Math.round((new Date(value) - Date.now()) / 60000);
  if (Math.abs(minutes) < 60) return relative.format(minutes, 'minute');
  if (Math.abs(minutes) < 60 * 24) return relative.format(Math.round(minutes / 60), 'hour');
  const days = Math.round(minutes / (60 * 24));
  if (Math.abs(days) < 45) return relative.format(days, 'day');
  return relative.format(Math.round(days / 30.4), 'month');
}

export const formatDate = (value) => new Date(value).toLocaleDateString('en', { day: 'numeric', month: 'short', year: 'numeric' });

const CLOSED = { not_planned: 'as not planned', duplicate: 'as a duplicate' };

export function describeClosing({ issue, author, reason }) {
  return issue ? `${author.login} closed this ${CLOSED[reason] ?? 'as done'}` : 'Closed without merging';
}

export function describeStep({ step, people, teams, failing, approved, pull }) {
  const names = listNames(people, teams);
  switch (step) {
    case 'conflict': return 'Has a merge conflict';
    case 'failing': return failing.length === 1 ? `${failing[0]} is failing` : `${failing.length || 'Some'} checks are failing`;
    case 'answer': return `${names} wrote last and may expect an answer`;
    case 'draft': return 'Still a draft';
    case 'place': return 'A draft, until another pull request there is merged or closed';
    case 'approve_ci': return 'Tests can’t start until a maintainer allows them';
    case 'running': return approved ? 'Approved, checks are running' : 'Checks are running';
    case 'merge': return 'Approved and ready to merge';
    case 'review_again': return `Needs another look from ${names}`;
    case 'own_pull': return `Pull request #${pull.number} will close it`;
    case 'their_pull': return `${names} is working on it in pull request #${pull.number}`;
    case 'yours': return 'Assigned to the author';
    case 'assigned': return `Assigned to ${names}`;
    case 'reply': return `Needs a reply from ${names}`;
    case 'no_reply': return 'No reply yet';
    default: return names ? `Needs a review from ${names}` : 'Needs a review';
  }
}

export function giveAdvice({ step, days }, limit) {
  switch (step) {
    case 'conflict': return 'Merge the latest main branch into yours, fix the marked lines and push.';
    case 'failing': return 'Open the failing check and read the end of its log. If it has nothing to do with the change, say so in a comment.';
    case 'answer': return 'Read the latest comment and reply, even if it is only to say that you are on it.';
    case 'draft': return 'Click “Ready for review” on GitHub when it is finished.';
    case 'place': return `This repository allows ${limit} open pull requests per person. When one of the others is merged or closed, click “Ready for review” on this one.`;
    case 'approve_ci': return days < 7
      ? 'Nothing to do yet. New contributors need a maintainer to start their tests.'
      : 'One short, friendly comment is fine now. The maintainers may not know that the tests need their approval.';
    case 'running': return 'Nothing to do. Look again in a few minutes.';
    case 'merge': return 'Nothing to do. A maintainer will merge it.';
    case 'own_pull': return 'Nothing to do here. The issue closes when the pull request is merged.';
    case 'their_pull': return 'It helps to try that change and say whether it solves the problem.';
    case 'yours': return 'Open a pull request for it, or say so if there is no time for it.';
    case 'assigned': return 'Nothing to do. Somebody has taken it.';
    default: return days < 7
      ? 'Nothing to do yet. Give it about a week before asking again.'
      : 'One short, friendly comment is fine now.';
  }
}

export const WAITING = { you: 'the author', maintainer: 'a maintainer', CI: 'the checks', pull: 'a pull request' };

export const TOPICS = {
  limit: 'Number of open pull requests',
  issue: 'Open an issue first',
  ai: 'AI tools',
  security: 'Security problems',
  agreement: 'Sign-off',
  changelog: 'Changelog',
  tests: 'Tests',
  format: 'Formatting',
};
