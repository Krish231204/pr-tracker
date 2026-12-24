import { useId, useState } from 'react';
import { useApi } from './api.js';
import { chooseNext, isDue, listSteps, summarizeNext } from './badges.js';
import { Avatar, External, Medal, Problem, Skeleton } from './parts.jsx';
import { plural, readName } from './phrases.js';

// Makes the line that names a co-author, which is easy to get wrong by hand.
function CoAuthor() {
  const [value, setValue] = useState('');
  const [user, setUser] = useState(null);
  const [copied, setCopied] = useState(false);
  const { data, error } = useApi('coauthor', user && { user });
  const id = useId();
  function onSubmit(event) {
    event.preventDefault();
    setCopied(false);
    setUser(readName(value) || null);
  }
  async function copy() {
    try {
      await navigator.clipboard.writeText(data.line);
      setCopied(true);
    } catch {
      setCopied(false); // the browser said no; one click on the line selects all of it
    }
  }
  return (
    <form className="coauthor" onSubmit={onSubmit}>
      <label htmlFor={id}>GitHub username of the other person</label>
      <div className="field">
        <input id={id} value={value} onChange={(event) => setValue(event.target.value)} maxLength={80} required
          autoComplete="off" autoCapitalize="none" spellCheck="false" />
        <button type="submit" className="quiet">Make the line</button>
      </div>
      <div aria-live="polite">
        {error && <p className="wrong">{error}</p>}
        {data && (
          <div className="line">
            <Avatar src={data.avatar} size={28} />
            <code>{data.line}</code>
            <button type="button" className="quiet" onClick={copy}>{copied ? 'Copied' : 'Copy'}</button>
          </div>
        )}
      </div>
    </form>
  );
}

function Target({ badge, report, data, isMe }) {
  const steps = listSteps(badge, report, data, isMe).filter(Boolean);
  return (
    <li className="target">
      <Medal badge={badge} size={92} ring />
      <div>
        <h3>{badge.name}{badge.tier > 0 && ` x${badge.tier + 1}`}</h3>
        <p className="target-count">{summarizeNext(badge)}</p>
        <ul>
          {steps.map((step) => (step.url
            ? <li key={step.url}><External href={step.url}>{step.text}</External></li>
            : <li key={step}>{step}</li>))}
        </ul>
        {badge.key === 'pair-extraordinaire' && !isDue(badge) && <CoAuthor />}
      </div>
    </li>
  );
}

export default function Badges({ report, badges: { data, error, wrong, retry }, isMe }) {
  if (error) return <Problem text={error} retry={wrong ? null : retry} />;
  if (!data) return <Skeleton rows={6} />;
  const earned = data.badges.filter((badge) => badge.earned);
  const who = isMe ? 'You have' : `${report.user.name} has`;
  return (
    <>
      <div className="lead">
        <div>
          <h1>{data.readable ? `${who} ${earned.length === 0 ? 'no badges yet' : plural(earned.length, 'badge')}` : 'Badges'}</h1>
          <p>{data.readable ? 'The achievements that GitHub shows on the profile.' : 'The profile shows no achievements at the moment. They may be switched off in its settings, so this page goes by the numbers.'}</p>
        </div>
      </div>
      {earned.length > 0 && (
        <ul className="cabinet">
          {earned.map((badge) => (
            <li key={badge.key}>
              <Medal badge={badge} size={112} />
              <b>{badge.name}</b>
              <span>{badge.tier > 1 ? `x${badge.tier}` : 'Earned'}</span>
            </li>
          ))}
        </ul>
      )}
      <section className="targets">
        <h2>What to get next</h2>
        <ul>
          {chooseNext(data.badges).map((badge) => <Target key={badge.key} badge={badge} report={report} data={data} isMe={isMe} />)}
        </ul>
        <p className="note">GitHub doesn’t say how many of something a badge needs. These numbers are the ones that people have worked out. GitHub counts private work as well, but this page can only see public work.</p>
      </section>
      <section className="narrow">
        <h2>Profile highlight</h2>
        <p>
          {data.developer_program
            ? 'Developer Program Member is on the profile.'
            : 'Developer Program Member is free. It is meant for people who build something with GitHub’s API.'}
        </p>
        {!data.developer_program && <External href="https://docs.github.com/en/get-started/exploring-integrations/github-developer-program">How to join</External>}
      </section>
    </>
  );
}
