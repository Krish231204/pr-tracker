// What to do for each GitHub achievement. GitHub does not explain them, so this is what people have found out.
import { plural } from './phrases.js';

const UNITS = {
  'pull-shark': ['merged pull request'],
  'pair-extraordinaire': ['merged pull request with a co-author', 'merged pull requests with a co-author'],
  'galaxy-brain': ['accepted answer'],
  starstruck: ['star'],
};

// Private work counts for GitHub but is not visible here, so an earned badge can prove more than the public number.
export const reached = (badge) => Math.max(badge.count, badge.least);

// The number is high enough, but GitHub does not show the badge yet.
export const isDue = (badge) => badge.count !== null && badge.next !== null && badge.count >= badge.next;

// The closest ones first: due, then the ones that take minutes, then by progress. The one that costs money is last.
function closeness(badge) {
  if (isDue(badge)) return 3;
  if (badge.key === 'public-sponsor') return -1;
  if (badge.count === null) return 2;
  return reached(badge) / badge.next;
}

export const chooseNext = (badges) => badges
  .filter((badge) => badge.next !== null)
  .sort((a, b) => closeness(b) - closeness(a));

export function summarizeNext(badge) {
  if (badge.count === null) return badge.key === 'public-sponsor' ? 'Costs money' : 'Takes a few minutes';
  const [unit, units] = UNITS[badge.key];
  if (isDue(badge)) return `${plural(badge.count, unit, units)}. It took about ${badge.next} for others, so GitHub may add it soon.`;
  return `${badge.count < badge.least ? 'At least ' : ''}${reached(badge)} of ${plural(badge.next, unit, units)}`;
}

function pace(recent, left) {
  if (recent === 0) return null;
  const months = left / recent;
  return `${recent} ${recent === 1 ? 'was' : 'were'} merged in the last 30 days. At this pace it takes about ${months < 1.5 ? 'a month' : `${Math.round(months)} months`}.`;
}

// Returns the steps as text, or as { text, url } if there is a page to go to.
export function listSteps(badge, report, { pulls, top_repository: topRepository }, isMe) {
  const { login } = report.user;
  switch (badge.key) {
    case 'pull-shark': {
      const left = badge.next - reached(badge);
      const hidden = badge.count < badge.least;
      return [
        hidden && `${badge.count === 0 ? 'None are public, so they' : `Only ${badge.count} ${badge.count === 1 ? 'is' : 'are'} public, so the others`} are probably in private repositories. GitHub counts those too, but shows them only to ${isMe ? 'you' : login}.`,
        hidden && { text: isMe ? 'See the exact number on GitHub' : `See the exact number (signed in as ${login})`, url: `https://github.com/pulls?q=${encodeURIComponent(`is:pr is:merged author:${login}`)}` },
        pulls.own > 0 && `${pulls.own} of them ${pulls.own === 1 ? 'is' : 'are'} in ${isMe ? 'your' : 'their'} own repositories.`,
        `Get ${hidden ? 'up to ' : ''}${left} more merged. ${pulls.own > 0 ? 'Every repository counts, including your own.' : 'Your own repositories count too, if you merge a branch with a pull request instead of pushing straight to main.'}`,
        pulls.open > 0 && `${plural(pulls.open, 'open pull request')} will count as soon as ${pulls.open === 1 ? 'it is' : 'they are'} merged.`,
        pace(pulls.recent, left),
      ];
    }
    case 'pair-extraordinaire':
      return isDue(badge)
        ? ['Nothing to do. GitHub can take days or weeks to update a badge.']
        : [
          'Work on a branch with someone, in any repository. It counts for both of you.',
          'End a commit message with an empty line and then the line that names the other person. The form below makes that line.',
          'Open a pull request for the branch and merge it.',
        ];
    case 'galaxy-brain': {
      const known = Object.entries(report.repositories).filter(([, repository]) => repository.discussions).map(([name]) => name);
      return [
        'Answer a question in the Discussions of a project you know. It counts when your reply is marked as the answer.',
        ...known.slice(0, 3).map((name) => ({ text: `Open questions in ${name}`, url: `https://github.com/${name}/discussions?discussions_q=is%3Aopen+is%3Aunanswered` })),
      ];
    }
    case 'starstruck':
      return [
        topRepository ? `The most starred repository so far is ${topRepository}.` : 'Pick one repository that solves a problem other people have too.',
        'Give it a clear README with a picture, pin it on the profile, and show it where people have the problem it solves.',
        'Don’t trade or buy stars. That is against GitHub’s rules.',
      ];
    case 'quickdraw':
      return ['Open an issue in one of your own repositories.', 'Close it within five minutes.'];
    case 'yolo':
      return ['Open a pull request in one of your own repositories and ask someone for a review.', 'Merge it before the review arrives. Only do this where nobody minds.'];
    case 'public-sponsor':
      return ['Sponsor a developer or a project through GitHub Sponsors. It is fine to skip this one.'];
    default:
      return [];
  }
}
