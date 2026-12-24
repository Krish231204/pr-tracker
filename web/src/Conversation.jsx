// What the pages of a pull request and of an issue have in common.
import { GitCommitIcon } from '@phosphor-icons/react/dist/csr/GitCommit';
import { GitMergeIcon } from '@phosphor-icons/react/dist/csr/GitMerge';
import { XCircleIcon } from '@phosphor-icons/react/dist/csr/XCircle';
import { useState } from 'react';
import { Avatar, External, Time, Written } from './parts.jsx';
import { WAITING, describeClosing, describeStep, formatDate, giveAdvice, plural } from './phrases.js';

const DID = {
  comment: 'commented', commented: 'reviewed', approved: 'approved this', changes_requested: 'asked for changes',
  dismissed: 'reviewed', thread: 'commented on the code', merged: 'merged this',
};

export function Now({ item, isMe, aside }) {
  const { status } = item;
  if (!status) return null;
  const onAuthor = status.waiting_on === 'you';
  const who = onAuthor && isMe ? 'you' : WAITING[status.waiting_on];
  return (
    <section className={onAuthor ? 'now urgent' : 'now'}>
      <h2>Waiting on {who}{status.days > 0 && `, ${plural(status.days, 'day')} now`}</h2>
      <p><b>{describeStep(status)}.</b> {giveAdvice(status, item.limit)}</p>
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
        <span>{item.kind === 'merged' ? `${item.author.login} merged this` : describeClosing(item)} <Time at={item.at} />{fresh}</span>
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

export function Conversation({ item: about, since }) {
  const [withBots, setWithBots] = useState(false);
  const isBot = (item) => item.author?.bot && item.kind !== 'merged';
  const bots = about.timeline.filter(isBot).length;
  const items = withBots ? about.timeline : about.timeline.filter((item) => !isBot(item));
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
          <p className="said-by"><Avatar src={about.author.avatar} size={28} /><span><b>{about.author.login}</b> opened this <Time at={about.created} /></span></p>
          {about.description ? <Written html={about.description} /> : <p>No description.</p>}
        </li>
      </ol>
    </section>
  );
}

export function Milestone({ milestone }) {
  if (!milestone) return null;
  return (
    <section>
      <h2>Planned for</h2>
      <p><External href={milestone.url}>{milestone.title}</External>{milestone.dueOn && `, due ${formatDate(milestone.dueOn)}`}</p>
    </section>
  );
}
