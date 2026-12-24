import { CheckCircleIcon } from '@phosphor-icons/react/dist/csr/CheckCircle';
import { ClockIcon } from '@phosphor-icons/react/dist/csr/Clock';
import { GitCommitIcon } from '@phosphor-icons/react/dist/csr/GitCommit';
import { GitMergeIcon } from '@phosphor-icons/react/dist/csr/GitMerge';
import { XCircleIcon } from '@phosphor-icons/react/dist/csr/XCircle';
import { useState } from 'react';
import { Link } from './address.jsx';
import { Avatar, External, Problem, Skeleton, Time, Title, Written } from './parts.jsx';
import { WAITING, describeStep, formatDate, giveAdvice, plural } from './phrases.js';
import { useApi } from './api.js';

const STATES = { open: 'Open', draft: 'Draft', merged: 'Merged', closed: 'Closed' };
const DID = {
  comment: 'commented', commented: 'reviewed', approved: 'approved this', changes_requested: 'asked for changes',
  dismissed: 'reviewed', thread: 'commented on the code', merged: 'merged this',
};

function Now({ pull, isMe, aside }) {
  const { status } = pull;
  if (!status) return null;
  const onAuthor = status.waiting_on === 'you';
  const who = onAuthor && isMe ? 'you' : WAITING[status.waiting_on];
  return (
    <section className={onAuthor ? 'now urgent' : 'now'}>
      <h2>Waiting on {who}{status.days > 0 && `, ${plural(status.days, 'day')} now`}</h2>
      <p><b>{describeStep(status)}.</b> {giveAdvice(status, pull.limit)}</p>
      {isMe && onAuthor && aside && (
        <button type="button" className="quiet" onClick={aside.toggle}>
          {aside.active ? 'Bring back to “Needs you”' : 'Set aside until something changes'}
        </button>
      )}
    </section>
  );
}

function Entry({ item, since }) {
  const fresh = since && new Date(item.at) > since && <em className="tag">New</em>;
  if (item.kind === 'commit') {
    return <li className="event"><GitCommitIcon size={18} aria-label="Commit" /><span>{item.text} <Time at={item.at} /></span></li>;
  }
  if (item.kind === 'merged' || item.kind === 'closed') {
    return (
      <li className="event strong">
        {item.kind === 'merged' ? <GitMergeIcon size={18} weight="bold" aria-hidden="true" /> : <XCircleIcon size={18} aria-hidden="true" />}
        <span>{item.kind === 'merged' ? `${item.author.login} merged this` : 'Closed without merging'} <Time at={item.at} />{fresh}</span>
      </li>
    );
  }
  const comments = item.comments ?? [item];
  return (
    <li className="said">
      <p className="said-by">
        <Avatar src={item.author.avatar} size={28} />
        <span><b>{item.author.login}</b> {DID[item.kind]} <Time at={item.at} />{fresh}</span>
        {item.resolved && <em className="tag plain">Resolved</em>}
        <External href={item.url} className="push">Reply</External>
      </p>
      {item.path && <p className="said-where"><code>{item.path}{item.line ? `:${item.line}` : ''}</code></p>}
      {comments.map((comment, index) => (comment.html || index > 0) && (
        <div key={comment.at} className={index > 0 ? 'answer' : undefined}>
          {index > 0 && <p className="said-by"><Avatar src={comment.author.avatar} size={20} /><b>{comment.author.login}</b> <Time at={comment.at} /></p>}
          <Written html={comment.html} />
        </div>
      ))}
    </li>
  );
}

function Conversation({ pull, since }) {
  const [withBots, setWithBots] = useState(false);
  const isBot = (item) => item.author?.bot && item.kind !== 'merged';
  const bots = pull.timeline.filter(isBot).length;
  const items = withBots ? pull.timeline : pull.timeline.filter((item) => !isBot(item));
  return (
    <section>
      <div className="section-head">
        <h2>Conversation, latest first</h2>
        {bots > 0 && (
          <label className="check"><input type="checkbox" checked={withBots} onChange={(event) => setWithBots(event.target.checked)} />
            Show {plural(bots, 'comment')} by bots</label>
        )}
      </div>
      <ol className="timeline">
        {items.map((item) => <Entry key={`${item.kind}${item.at}${item.url}`} item={item} since={since} />)}
        <li className="said">
          <p className="said-by"><Avatar src={pull.author.avatar} size={28} /><span><b>{pull.author.login}</b> opened this <Time at={pull.created} /></span></p>
          {pull.description ? <Written html={pull.description} /> : <p>No description.</p>}
        </li>
      </ol>
    </section>
  );
}

function Checks({ checks }) {
  const { passed, failing, running, state } = checks;
  if (state === 'none' && passed === 0) return <section><h2>Checks</h2><p>This pull request has no checks.</p></section>;
  return (
    <section>
      <h2>Checks</h2>
      <ul className="facts">
        {state === 'needs approval' && <li><ClockIcon size={18} aria-hidden="true" />Some wait for a maintainer’s approval</li>}
        {failing.map((check) => (
          <li key={check.name} className="bad"><XCircleIcon size={18} weight="fill" aria-label="Failing" />
            {check.url ? <External href={check.url}>{check.name}</External> : check.name}</li>
        ))}
        {running.length > 0 && <li><ClockIcon size={18} aria-hidden="true" />{running.length} running</li>}
        {passed > 0 && <li className="good"><CheckCircleIcon size={18} weight="fill" aria-hidden="true" />{passed} passed</li>}
      </ul>
    </section>
  );
}

export default function Pull({ repo, number, since, isMe, aside }) {
  const { data: pull, error, wrong, retry } = useApi('pull', { repo, number });
  if (error) return <Problem text={error} retry={wrong ? null : retry} />;
  if (!pull) return <Skeleton rows={7} />;
  return (
    <>
      <div className="lead">
        <div>
          <p className="crumb"><Avatar src={pull.avatar} size={24} square /><Link to={{ view: 'repository', repo }}>{repo}</Link> #{number}</p>
          <h1 className="long"><Title text={pull.title} /></h1>
          <p>{STATES[pull.state]}, by {pull.author.login}. <External href={pull.url}>Open on GitHub</External></p>
        </div>
      </div>
      <div className="split">
        <div className="stack">
          <Now pull={pull} isMe={isMe(pull.author.login)} aside={aside(pull)} />
          <Conversation pull={pull} since={since} />
        </div>
        <div className="stack">
          <Checks checks={pull.checks} />
          {pull.milestone && (
            <section>
              <h2>Planned for</h2>
              <p><External href={pull.milestone.url}>{pull.milestone.title}</External>{pull.milestone.dueOn && `, due ${formatDate(pull.milestone.dueOn)}`}</p>
            </section>
          )}
          {pull.issues.length > 0 && (
            <section>
              <h2>Closes</h2>
              <ul className="plain-list">{pull.issues.map((issue) => <li key={issue.number}><External href={issue.url}>#{issue.number} {issue.title}</External></li>)}</ul>
            </section>
          )}
          <section>
            <h2>{plural(pull.changes.files, 'changed file')}</h2>
            <ul className="files">
              {pull.changes.items.slice(0, 12).map((file) => (
                <li key={file.path}><code title={file.path}>{file.path.split('/').pop()}</code><span>+{file.additions} -{file.deletions}</span></li>
              ))}
            </ul>
            <External href={`${pull.url}/files`}>See the changes</External>
          </section>
        </div>
      </div>
    </>
  );
}
