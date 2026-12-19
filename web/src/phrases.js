// All sentences that depend on the data.

function listNames(people, teams) {
  const names = [...people, ...teams.map((team) => `the ${team} team`)];
  if (names.length <= 2) return names.join(' and ');
  return `${names[0]} and ${names.length - 1} others`;
}

export function describeStep({ step, people, teams }) {
  const names = listNames(people, teams);
  switch (step) {
    case 'conflict': return 'Has a merge conflict';
    case 'failing': return 'A check is failing';
    case 'answer': return `${names} is waiting for an answer`;
    case 'draft': return 'Still a draft';
    case 'approve_ci': return 'Tests can’t start until a maintainer allows them';
    case 'running': return 'Checks are running';
    case 'merge': return 'Approved and ready to merge';
    case 'review_again': return `Needs another look from ${names}`;
    default: return names ? `Needs a review from ${names}` : 'Needs a review';
  }
}

export function describeResult({ user, open }) {
  const count = (side) => open.items.filter((pr) => pr.waiting_on === side).length;
  const [yours, theirs] = [count('you'), count('maintainer')];
  const total = `${open.total} open pull request${open.total === 1 ? '' : 's'}`;
  // only the latest ones are looked at, so say it when there are more
  const summarize = (number, who) => (open.items.length < open.total
    ? `${total}. Of the ${open.items.length} updated last, ${number} wait on ${who}.`
    : `${total}, ${number === open.total ? 'all' : number} waiting on ${who}.`);
  if (open.total === 0) {
    return { side: null, title: 'No ball in play.', text: `${user.name} has no open pull requests in other people’s repositories.` };
  }
  if (yours > 0) {
    return { side: 'you', title: `The ball is in ${user.name}’s court.`, text: summarize(yours, user.name) };
  }
  if (theirs > 0) {
    return { side: 'maintainer', title: 'The ball is in the maintainers’ court.', text: summarize(theirs, 'a maintainer') };
  }
  return { side: 'CI', title: 'The ball is in the air.', text: `${total}, waiting for checks to finish.` };
}
