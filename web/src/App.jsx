import { GitPullRequestIcon } from '@phosphor-icons/react/dist/csr/GitPullRequest';
import { useEffect, useMemo, useState } from 'react';
import { AddressProvider, Link, useAddress } from './address.jsx';
import { useApi } from './api.js';
import Badges from './Badges.jsx';
import Issue from './Issue.jsx';
import Landing, { UserForm } from './Landing.jsx';
import Overview from './Overview.jsx';
import { Avatar, Problem, Skeleton } from './parts.jsx';
import Pull from './Pull.jsx';
import Repositories from './Repositories.jsx';
import Repository from './Repository.jsx';
import { recall, startVisit, useAside } from './storage.js';

// The example account also worked on a friend's private project. That is not open source, so it is left out.
const LEFT_OUT = { krish231204: ['KaushikVipransh/bg-remover-client'] };

function leaveOut(report) {
  const names = LEFT_OUT[report.user.login.toLowerCase()];
  if (!names) return report;
  const keep = (pull) => !names.includes(pull.repository);
  const drop = (part) => ({ total: part.total - part.items.filter((pull) => !keep(pull)).length, items: part.items.filter(keep) });
  const repositories = Object.fromEntries(Object.entries(report.repositories).filter(([name]) => !names.includes(name)));
  return { ...report, merged: drop(report.merged), open: drop(report.open), issues: drop(report.issues), repositories };
}

const TABS = [['overview', 'Overview'], ['badges', 'Badges'], ['repositories', 'Repositories']];
const TITLES = { overview: 'Overview', badges: 'Badges', repositories: 'Repositories' };

function Switch({ user }) {
  const own = recall('user');
  return (
    <div id="switch" popover="auto">
      <UserForm label={own ? 'Show another GitHub user' : 'Your GitHub username'} button="Show" own={!own} />
      {own && own.toLowerCase() !== user.toLowerCase() && <p><Link to={{ user: own, view: 'overview' }}>Back to {own}</Link></p>}
    </div>
  );
}

function Header({ user, avatar, view }) {
  const current = view === 'repository' ? 'repositories' : view;
  return (
    <header className="top">
      <Link className="wordmark" to={{ user: recall('user') ?? '', view: 'overview' }}><GitPullRequestIcon size={22} weight="bold" aria-hidden="true" />pr-tracker</Link>
      {user && (
        <nav aria-label="Views">
          {TABS.map(([key, label]) => <Link key={key} to={{ view: key }} aria-current={current === key ? 'page' : undefined}>{label}</Link>)}
        </nav>
      )}
      {user && (
        <>
          <button type="button" className="account" popoverTarget="switch"><Avatar src={avatar} size={28} /><span>{user}</span></button>
          <Switch key={user} user={user} />
        </>
      )}
    </header>
  );
}

function UserPages({ address }) {
  const { user, view } = address;
  const answer = useApi('report', { user });
  const badges = useApi('badges', { user });
  const report = useMemo(() => answer.data && leaveOut(answer.data), [answer.data]);
  const [isAside, toggleAside] = useAside(user);
  const [since] = useState(() => {
    const previous = startVisit(user);
    return previous === null ? null : new Date(previous);
  });
  const isMe = (login) => recall('user')?.toLowerCase() === login.toLowerCase();

  function page() {
    if (view === 'pull' || view === 'issue') {
      const Page = view === 'pull' ? Pull : Issue;
      const listed = report?.[view === 'pull' ? 'open' : 'issues'].items.find((pull) => pull.repository === address.repo && pull.number === address.number);
      const aside = () => listed && { active: isAside(listed), toggle: () => toggleAside(listed) };
      return <Page key={`${address.repo}${address.number}`} repo={address.repo} number={address.number} since={since} isMe={isMe} aside={aside} />;
    }
    if (view === 'repository') return <Repository key={address.repo} repo={address.repo} report={report} isMe={isMe(user)} />;
    if (answer.error) {
      return (
        <Problem text={answer.error} retry={answer.wrong ? null : answer.retry}>
          {answer.wrong && <UserForm label="GitHub username" button="Show" own={isMe(user)} />}
        </Problem>
      );
    }
    if (!report) return <Skeleton rows={6} />;
    if (view === 'badges') return <Badges report={report} badges={badges} isMe={isMe(user)} />;
    if (view === 'repositories') return <Repositories report={report} />;
    return <Overview report={report} badges={badges} since={since} isMe={isMe(user)} isAside={isAside} />;
  }

  return (
    <>
      <Header user={report?.user.login ?? user} avatar={report?.user.avatar} view={view} />
      <main>{page()}</main>
    </>
  );
}

function Pages() {
  const { address } = useAddress();
  const { user, view, repo, number } = address;
  useEffect(() => {
    const name = { pull: `${repo}#${number}`, issue: `${repo}#${number}`, repository: repo }[view] ?? TITLES[view];
    document.title = user ? `${name} · ${user} · pr-tracker` : 'pr-tracker: keep up with your open-source work';
  }, [user, view, repo, number]);
  if (user) return <UserPages key={user.toLowerCase()} address={address} />;
  if (['pull', 'issue', 'repository'].includes(view)) {
    const Page = view === 'pull' ? Pull : Issue;
    return (
      <>
        <Header />
        <main>
          {view === 'repository'
            ? <Repository repo={repo} report={null} isMe={false} />
            : <Page repo={repo} number={number} since={null} isMe={() => false} aside={() => null} />}
        </main>
      </>
    );
  }
  return <><Header /><Landing /></>;
}

export default function App() {
  return (
    <AddressProvider>
      <Pages />
      <footer>
        <p>Made by <a href="https://github.com/Krish231204">Krish</a>. The code is <a href="https://github.com/Krish231204/pr-tracker">on GitHub</a>, with a version for the terminal.</p>
      </footer>
    </AddressProvider>
  );
}
