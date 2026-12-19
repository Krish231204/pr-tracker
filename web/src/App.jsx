import { GithubLogoIcon } from '@phosphor-icons/react/dist/csr/GithubLogo';
import { useEffect, useState } from 'react';
import Court from './Court.jsx';
import Rules from './Rules.jsx';
import Scoreboard from './Scoreboard.jsx';
import Terminal from './Terminal.jsx';
import { describeResult } from './phrases.js';

// What a first-time visitor sees. The left-out repository is a private side project, not a contribution.
const EXAMPLE = { user: 'Krish231204', leaveOut: ['KaushikVipransh/bg-remover-client'] };

function readAddress() {
  const params = new URLSearchParams(window.location.search);
  const user = params.get('user') || EXAMPLE.user;
  const isExample = user.toLowerCase() === EXAMPLE.user.toLowerCase();
  return { user, leaveOut: isExample ? EXAMPLE.leaveOut : [] };
}

export default function App() {
  const [address, setAddress] = useState(readAddress);
  const [input, setInput] = useState(address.user);
  const [result, setResult] = useState({ user: null, report: null, error: null });
  const loading = result.user !== address.user;

  useEffect(() => {
    const controller = new AbortController();
    const finish = (outcome) => setResult({ user: address.user, report: null, error: null, ...outcome });
    fetch(`/api/report?user=${encodeURIComponent(address.user)}`, { signal: controller.signal })
      .then(async (response) => {
        const data = await response.json();
        finish(response.ok ? { report: data } : { error: data.error });
      })
      .catch((error) => {
        if (error.name !== 'AbortError') finish({ error: 'The report did not load. Check your connection and try again.' });
      });
    return () => controller.abort();
  }, [address]);

  useEffect(() => {
    const onBack = () => {
      const next = readAddress();
      setAddress(next);
      setInput(next.user);
    };
    window.addEventListener('popstate', onBack);
    return () => window.removeEventListener('popstate', onBack);
  }, []);

  function handleSubmit(event) {
    event.preventDefault();
    const user = input.trim().replace(/^@/, '');
    if (!user) return;
    window.history.pushState(null, '', `?user=${encodeURIComponent(user)}`);
    setResult((previous) => ({ ...previous, user: null }));
    setAddress(readAddress());
  }

  const report = loading ? null : result.report;
  const error = loading ? null : result.error;
  const headline = report
    ? describeResult(report)
    : { side: null, title: error ? 'Out.' : 'Whose court is the ball in?', text: error ?? `Looking up ${address.user}…` };

  return (
    <>
      <header className="top">
        <a className="wordmark" href="/"><img src="/ball.svg" alt="" width="22" height="22" />pr-tracker</a>
        <a className="source" href="https://github.com/Krish231204/pr-tracker"><GithubLogoIcon size={20} weight="fill" />Source</a>
      </header>
      <main>
        <div className="intro">
          <div aria-live="polite">
            <h1>{headline.title}</h1>
            <p>{headline.text}</p>
          </div>
          <form onSubmit={handleSubmit}>
            <label htmlFor="user">GitHub username</label>
            <div className="field">
              <input id="user" value={input} onChange={(event) => setInput(event.target.value)} maxLength={40}
                autoComplete="off" autoCapitalize="none" spellCheck="false" aria-invalid={Boolean(error)} />
              <button type="submit">Check</button>
            </div>
          </form>
        </div>
        <Court key={address.user} report={report} side={headline.side} loading={loading} />
        {report && report.merged.total > 0 && <Scoreboard report={report} leaveOut={address.leaveOut} />}
        <Rules />
        <Terminal />
      </main>
      <footer>Made by <a href="https://github.com/Krish231204">Krish</a></footer>
    </>
  );
}
