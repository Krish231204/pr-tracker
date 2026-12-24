import { SquareIcon } from '@phosphor-icons/react/dist/csr/Square';
import { Link } from './address.jsx';
import { useApi } from './api.js';
import { Avatar, External, Problem, PullRow, Skeleton, Time, Title } from './parts.jsx';
import { TOPICS, formatDate, listNames, plural } from './phrases.js';
import { countWork } from './Repositories.jsx';

function Places({ limit, used, isMe }) {
  return (
    <div className="places">
      <span aria-hidden="true">{Array.from({ length: limit }, (_, index) => <i key={index} className={index < used ? 'used' : undefined} />)}</span>
      <p>
        {used !== null && <b>{used >= limit ? `All ${limit} places are used. ` : `${limit - used} of ${limit} places free. `}</b>}
        {isMe ? 'You' : 'One person'} can have {limit} open pull requests here. Drafts don’t count.
      </p>
    </div>
  );
}

function Rules({ repository, used, isMe }) {
  const { rules, checklist, guide, limit } = repository;
  const topics = Object.keys(TOPICS).filter((topic) => (
    rules.some((rule) => rule.topic === topic) && !(topic === 'limit' && limit))); // the places above say it already
  const nothing = topics.length === 0 && checklist.length === 0 && !limit;
  return (
    <section>
      <h2>Before you open a pull request</h2>
      {limit && <Places limit={limit} used={used} isMe={isMe} />}
      {topics.length > 0 && (
        <dl className="rules">
          {topics.map((topic) => (
            <div key={topic}>
              <dt>{TOPICS[topic]}</dt>
              <dd>
                {rules.filter((rule) => rule.topic === topic).map((rule) => <p key={rule.text}>{rule.text}</p>)}
              </dd>
            </div>
          ))}
        </dl>
      )}
      {checklist.length > 0 && (
        <>
          <h3>What the pull request form asks you to confirm</h3>
          <ul className="boxes">{checklist.map((item) => <li key={item}><SquareIcon size={18} aria-hidden="true" />{item}</li>)}</ul>
        </>
      )}
      {nothing && <p>{guide ? 'The contributing guide has no rules that could be picked out here.' : 'This repository has no contributing guide and no pull request form.'} Look at a few merged pull requests and do it the same way.</p>}
      <p className="links">
        {guide && <External href={guide.url}>Read the whole guide</External>}
        {guide?.links.map((link) => <External key={link.url} href={link.url}>{link.text}</External>)}
        {repository.security && <External href={repository.security}>Security policy</External>}
        {repository.conduct && <External href={repository.conduct}>Code of conduct</External>}
      </p>
    </section>
  );
}

function Pace({ pace }) {
  if (pace.outside === 0) return null;
  const time = pace.days < 1 ? 'a day' : plural(Math.round(pace.days), 'day');
  return (
    <section>
      <h2>How fast it moves</h2>
      <p>Half of the merged pull requests from outside were merged within <b>{time}</b>.</p>
      {pace.by_bots && <p className="mergers">A bot merges them once they are approved.</p>}
      {!pace.by_bots && pace.mergers.length > 0 && (
        <p className="mergers">
          <span>{pace.mergers.map((merger) => <Avatar key={merger.login} src={merger.avatar} size={28} />)}</span>
          Merged by {listNames(pace.mergers.map((merger) => merger.login))}
        </p>
      )}
      <small>From {pace.outside} pull requests by outside contributors, among the last {pace.sample} merged ones.</small>
    </section>
  );
}

function InProgress({ repository }) {
  const { open, milestones, release } = repository;
  const planned = milestones.filter((milestone) => milestone.due);
  return (
    <section>
      <h2>Being worked on now</h2>
      <p>
        {plural(open.total, 'open pull request')}.
        {planned.map((milestone) => ` Next release: ${milestone.title}, ${milestone.percent}% done, due ${formatDate(milestone.due)}.`)}
        {release && <> Latest release: <External href={release.url} className="whole">{release.tagName}</External>, <Time at={release.publishedAt} />.</>}
      </p>
      <ul className="card compact">
        {open.items.map((pull) => (
          <li key={pull.number}>
            <Link to={{ view: 'pull', repo: repository.name, number: pull.number }}>
              <Avatar src={pull.author.avatar} size={28} />
              <span><Title text={pull.title} /><small>#{pull.number} by {pull.author.login}{pull.draft && ', draft'}, <Time at={pull.updated} /></small></span>
            </Link>
          </li>
        ))}
      </ul>
    </section>
  );
}

function Work({ report, repository, isMe }) {
  const here = (pull) => pull.repository.toLowerCase() === repository.name.toLowerCase();
  const open = report?.open.items.filter(here) ?? [];
  const merged = report?.merged.items.filter(here) ?? [];
  const issues = report?.issues.items.filter(here) ?? [];
  if (open.length + merged.length + issues.length === 0) return null;
  const whose = isMe ? 'Your' : `${report.user.name}’s`;
  return (
    <section>
      <h2>{whose} {open.length + merged.length > 0 ? 'pull requests' : 'issues'} here</h2>
      {open.length > 0 && <ul className="card rows">{open.map((pull) => <PullRow key={pull.number} pull={pull} avatar={repository.avatar} />)}</ul>}
      {merged.length > 0 && (
        <details open={open.length === 0}>
          <summary>{merged.length} merged</summary>
          <ul className="plain-list">
            {merged.map((pull) => (
              <li key={pull.number}><Link to={{ view: 'pull', repo: pull.repository, number: pull.number }}><Title text={pull.title} /></Link> <Time at={pull.at} /></li>
            ))}
          </ul>
        </details>
      )}
      {issues.length > 0 && (
        <>
          {open.length + merged.length > 0 && <h3>{whose} open issues here</h3>}
          <ul className="card rows">{issues.map((issue) => <PullRow key={issue.number} pull={issue} avatar={repository.avatar} view="issue" />)}</ul>
        </>
      )}
    </section>
  );
}

export default function Repository({ repo, report, isMe }) {
  const { data: repository, error, wrong, retry } = useApi('repository', { repo });
  if (error) return <Problem text={error} retry={wrong ? null : retry} />;
  if (!repository) return <Skeleton rows={7} />;
  const used = report ? countWork(report)[repository.name]?.ready ?? 0 : null; // null while the report is loading
  const facts = [repository.language, `${plural(repository.stars, 'star')}`].filter(Boolean).join(', ');
  return (
    <>
      <div className="lead">
        <div>
          <p className="crumb"><Avatar src={repository.avatar} size={24} square />{facts}</p>
          <h1 className="long">{repository.name}</h1>
          <p>{repository.description} <External href={repository.url}>Open on GitHub</External></p>
        </div>
      </div>
      <div className="split">
        <div className="stack">
          <Rules repository={repository} used={used} isMe={isMe} />
          <Work report={report} repository={repository} isMe={isMe} />
        </div>
        <div className="stack">
          <Pace pace={repository.pace} />
          <InProgress repository={repository} />
          {repository.starters.total > 0 && (
            <section>
              <h2>Good first issues</h2>
              <ul className="plain-list">{repository.starters.items.map((issue) => <li key={issue.number}><Link to={{ view: 'issue', repo: repository.name, number: issue.number }}><Title text={issue.title} /></Link></li>)}</ul>
            </section>
          )}
        </div>
      </div>
    </>
  );
}
