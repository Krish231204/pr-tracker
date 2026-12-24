import { CheckCircleIcon } from '@phosphor-icons/react/dist/csr/CheckCircle';
import { ClockIcon } from '@phosphor-icons/react/dist/csr/Clock';
import { XCircleIcon } from '@phosphor-icons/react/dist/csr/XCircle';
import { Link } from './address.jsx';
import { useApi } from './api.js';
import { Conversation, Milestone, Now } from './Conversation.jsx';
import { Avatar, External, Problem, Skeleton, Title } from './parts.jsx';
import { plural } from './phrases.js';

const STATES = { open: 'Open', draft: 'Draft', merged: 'Merged', closed: 'Closed' };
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
          <Now item={pull} isMe={isMe(pull.author.login)} aside={aside(pull)} />
          <Conversation item={pull} since={since} />
        </div>
        <div className="stack">
          <Checks checks={pull.checks} />
          <Milestone milestone={pull.milestone} />
          {pull.issues.length > 0 && (
            <section>
              <h2>Closes</h2>
              <ul className="plain-list">{pull.issues.map((issue) => <li key={`${issue.repository}${issue.number}`}><Link to={{ view: 'issue', repo: issue.repository, number: issue.number }}>#{issue.number} <Title text={issue.title} /></Link></li>)}</ul>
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
