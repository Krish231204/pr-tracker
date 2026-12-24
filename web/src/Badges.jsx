import { chooseNext, listSteps, summarizeNext } from './badges.js';
import { External, Medal, Problem, Skeleton } from './parts.jsx';
import { plural } from './phrases.js';

function Target({ badge, report, topRepository }) {
  const steps = listSteps(badge, report, topRepository).filter(Boolean);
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
          {chooseNext(data.badges).map((badge) => <Target key={badge.key} badge={badge} report={report} topRepository={data.top_repository} />)}
        </ul>
        <p className="note">GitHub doesn’t say how many of something a badge needs. These numbers are the ones that people have worked out. Only public work is counted here.</p>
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
