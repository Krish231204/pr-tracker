import { Link } from './address.jsx';
import { useApi } from './api.js';
import { Conversation, Milestone, Now } from './Conversation.jsx';
import { Avatar, External, Problem, Skeleton, Title } from './parts.jsx';
import { listNames } from './phrases.js';

const STATES = { open: 'open', merged: 'merged', closed: 'closed' };

export default function Issue({ repo, number, since, isMe, aside }) {
  const { data: issue, error, wrong, retry } = useApi('issue', { repo, number });
  if (error) return <Problem text={error} retry={wrong ? null : retry} />;
  if (!issue) return <Skeleton rows={6} />;
  return (
    <>
      <div className="lead">
        <div>
          <p className="crumb"><Avatar src={issue.avatar} size={24} square /><Link to={{ view: 'repository', repo }}>{repo}</Link> #{number}</p>
          <h1 className="long"><Title text={issue.title} /></h1>
          <p>{issue.state === 'open' ? 'Open' : 'Closed'} issue, by {issue.author.login}. <External href={issue.url}>Open on GitHub</External></p>
        </div>
      </div>
      <div className="split">
        <div className="stack">
          <Now item={issue} isMe={isMe(issue.author.login)} aside={aside(issue)} />
          <Conversation item={issue} since={since} />
        </div>
        <div className="stack">
          <section>
            <h2>Pull requests for it</h2>
            {issue.pulls.length === 0 ? <p>None yet.</p> : (
              <ul className="plain-list">
                {issue.pulls.map((pull) => (
                  <li key={`${pull.repository}${pull.number}`}>
                    <Link to={{ view: 'pull', repo: pull.repository, number: pull.number }}>#{pull.number} <Title text={pull.title} /></Link>, {STATES[pull.state]}
                  </li>
                ))}
              </ul>
            )}
          </section>
          {issue.assignees.length > 0 && <section><h2>Assigned to</h2><p>{listNames(issue.assignees)}</p></section>}
          {issue.labels.length > 0 && <section><h2>Labels</h2><p>{issue.labels.join(', ')}</p></section>}
          <Milestone milestone={issue.milestone} />
        </div>
      </div>
    </>
  );
}
