import { CaretRightIcon } from '@phosphor-icons/react/dist/csr/CaretRight';
import { useState } from 'react';
import { Link, useAddress } from './address.jsx';
import { Avatar } from './parts.jsx';
import { plural } from './phrases.js';

function LookUp() {
  const { address, go } = useAddress();
  const [value, setValue] = useState('');
  const [wrong, setWrong] = useState(false);
  function onSubmit(event) {
    event.preventDefault();
    const match = /^(?:https?:\/\/github\.com\/)?([\w-]+\/[\w.-]+?)(?:\.git)?\/?$/.exec(value.trim());
    setWrong(!match);
    if (match) go({ user: address.user, view: 'repository', repo: match[1] });
  }
  return (
    <form className="look-up" onSubmit={onSubmit}>
      <label htmlFor="repository">Check another repository before you start</label>
      <div className="field">
        <input id="repository" value={value} onChange={(event) => setValue(event.target.value)} autoComplete="off" autoCapitalize="none"
          spellCheck="false" aria-invalid={wrong} aria-describedby="repository-help" />
        <button type="submit" className="button">Look up</button>
      </div>
      <small id="repository-help" className={wrong ? 'wrong' : undefined}>{wrong ? 'Write it as owner/name, or paste its GitHub address.' : 'For example django/django'}</small>
    </form>
  );
}

export function countWork(report) {
  const counts = {};
  const add = (pull, key) => {
    counts[pull.repository] ??= { merged: 0, open: 0, ready: 0, issues: 0 };
    counts[pull.repository][key] += 1;
  };
  report.merged.items.forEach((pull) => add(pull, 'merged'));
  report.open.items.forEach((pull) => {
    add(pull, 'open');
    if (!pull.draft) add(pull, 'ready');
  });
  report.issues.items.forEach((issue) => add(issue, 'issues'));
  return counts;
}

const total = ({ merged, open, issues }) => merged + open + issues;

export default function Repositories({ report }) {
  const counts = countWork(report);
  const names = Object.keys(counts).sort((a, b) => total(counts[b]) - total(counts[a]) || a.localeCompare(b));
  return (
    <>
      <div className="lead">
        <div>
          <h1>{names.length === 0 ? 'No repositories yet' : plural(names.length, 'repository', 'repositories')}</h1>
          <p>Open one to see what it asks for and what is being worked on.</p>
        </div>
        <LookUp />
      </div>
      <ul className="repositories">
        {names.map((name) => {
          const { merged, open, ready, issues } = counts[name];
          const { limit, avatar } = report.repositories[name];
          return (
            <li key={name}>
              <Link className="card row" to={{ view: 'repository', repo: name }}>
                <Avatar src={avatar} size={44} square />
                <span className="row-text">
                  <span className="row-title">{name}</span>
                  <span className="row-more">{[merged > 0 && `${merged} merged`, open > 0 && `${open} open`, issues > 0 && plural(issues, 'open issue')].filter(Boolean).join(', ')}</span>
                  {limit && <span className="row-step">{ready >= limit ? `All ${limit} places for open pull requests are used` : `${limit - ready} of ${limit} places free`}</span>}
                </span>
                <CaretRightIcon size={16} weight="bold" aria-hidden="true" />
              </Link>
            </li>
          );
        })}
      </ul>
    </>
  );
}
