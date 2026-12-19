const RULES = [
  ['you', 'There is a merge conflict'],
  ['you', 'A check failed'],
  ['you', 'Someone wrote after your last comment or push'],
  ['you', 'It is still a draft'],
  ['them', 'The tests need a maintainer’s approval to run'],
  ['air', 'Checks are running'],
  ['them', 'It is approved, but not merged'],
  ['them', 'Nothing above fits, so it needs a review'],
];
const SIDES = { you: 'Your court', them: 'Maintainers’ court', air: 'In the air' };

export default function Rules() {
  return (
    <section className="rules">
      <h2>The first rule that fits makes the call</h2>
      <ol>
        {RULES.map(([side, text]) => (
          <li key={text}>
            <span className={`mini ${side}`} role="img" aria-label={SIDES[side]} />
            <span>{text}</span>
          </li>
        ))}
      </ol>
      <p>
        A green check is not always a pass. Tests from a new contributor wait for approval, and GitHub leaves them out of
        the combined result. So a pull request can look green although no test has run. This page looks for that.
      </p>
    </section>
  );
}
