import { ArrowRightIcon } from '@phosphor-icons/react/dist/csr/ArrowRight';
import { GitMergeIcon } from '@phosphor-icons/react/dist/csr/GitMerge';
import { XCircleIcon } from '@phosphor-icons/react/dist/csr/XCircle';
import { Link } from './address.jsx';
import { chooseNext, summarizeNext } from './badges.js';
import { Avatar, Medal, PullRow, Skeleton, Time, Title } from './parts.jsx';
import { plural } from './phrases.js';

function headline({ user, open, issues }, pulls, others, isMe) {
  if (open.total + issues.total === 0) return 'Nothing is open';
  const who = isMe ? 'you' : user.name;
  if (pulls + others === 0) return `Nothing needs ${who} right now`;
  const what = [pulls > 0 && plural(pulls, 'pull request'), others > 0 && plural(others, 'issue')].filter(Boolean).join(' and ');
  return `${what} ${pulls + others === 1 ? 'needs' : 'need'} ${who}`;
}

function summary({ open, merged, issues }) {
  const shown = (list) => (list.items.length < list.total ? ` (the latest ${list.items.length} are shown)` : '');
  const parts = [
    open.total > 0 && `${plural(open.total, 'open pull request')}${shown(open)}`,
    merged.total > 0 && `${merged.total} merged`,
    issues.total > 0 && `${plural(issues.total, 'open issue')}${shown(issues)}`,
  ].filter(Boolean);
  if (parts.length === 0) return 'Pull requests and issues in other people’s projects show up here.';
  return `In other people’s projects: ${parts.length > 1 ? `${parts.slice(0, -1).join(', ')} and ${parts.at(-1)}` : parts[0]}.`;
}

const SAID = {
  approved: 'approved', changes_requested: 'asked for changes on', commented: 'reviewed', dismissed: 'reviewed',
  comment: 'commented on', code: 'commented on the code of', merged: 'merged', closed: 'closed',
};

const MARKS = {
  merged: <span className="merged-mark"><GitMergeIcon size={16} weight="bold" /></span>,
  closed: <span className="merged-mark"><XCircleIcon size={16} weight="bold" /></span>,
};

function News({ report, since }) {
  const merges = report.merged.items.map((pull) => ({ ...pull, kind: 'merged', author: pull.by, text: '' }));
  const items = [...report.activity, ...merges].sort((a, b) => new Date(b.at) - new Date(a.at)).slice(0, 6);
  if (items.length === 0) return null;
  return (
    <section>
      <h2>Latest news</h2>
      <ol className="news">
        {items.map((item) => (
          <li key={`${item.kind}${item.repository}${item.number}${item.at}`}>
            {MARKS[item.kind] ?? <Avatar src={item.author.avatar} size={28} />}
            <div>
              <Link to={{ view: item.issue ? 'issue' : 'pull', repo: item.repository, number: item.number }}>
                <b>{item.author.login}</b> {SAID[item.kind]} <Title text={item.title} />
              </Link>
              {item.text && <p>{item.text}</p>}
              <small>{item.repository}, <Time at={item.at} />{since && new Date(item.at) > since && <em className="tag">New</em>}</small>
            </div>
          </li>
        ))}
      </ol>
    </section>
  );
}

function NextBadge({ badges }) {
  const badge = chooseNext(badges)[0];
  if (!badge) return null;
  return (
    <section>
      <h2>Next badge</h2>
      <Link className="next-badge" to={{ view: 'badges' }}>
        <Medal badge={badge} size={76} ring />
        <span>
          <b>{badge.name}{badge.tier > 0 && ` x${badge.tier + 1}`}</b>
          {summarizeNext(badge)}
        </span>
      </Link>
    </section>
  );
}

const isIssue = (item) => 'pull' in item; // only issues say which pull request will close them

function Rows({ items, report, since }) {
  const fresh = (item) => since !== null && report.activity.some((news) => (
    news.repository === item.repository && news.number === item.number && new Date(news.at) > since));
  return items.map((item) => (
    <PullRow key={`${item.repository}${item.number}`} pull={item} fresh={fresh(item)} view={isIssue(item) ? 'issue' : 'pull'}
      avatar={report.repositories[item.repository].avatar} />
  ));
}

function Group({ title, items, urgent, ...rest }) {
  if (items.length === 0) return null;
  return (
    <section>
      <h2>{title}</h2>
      <ul className={urgent ? 'card rows urgent' : 'card rows'}><Rows items={items} {...rest} /></ul>
    </section>
  );
}

// Issues that wait on other people. Those that an own pull request will close are the same work twice, so they are folded.
function Issues({ items, ...rest }) {
  if (items.length === 0) return null;
  const covered = items.filter((issue) => issue.step === 'own_pull');
  const others = items.filter((issue) => issue.step !== 'own_pull');
  return (
    <section>
      <h2>Open issues</h2>
      {others.length > 0 && <ul className="card rows"><Rows items={others} {...rest} /></ul>}
      {covered.length > 0 && (
        <details>
          <summary>{covered.length} {others.length > 0 && 'more '}will close when {covered.length === 1 ? 'its pull request is' : 'their pull requests are'} merged</summary>
          <ul className="card rows"><Rows items={covered} {...rest} /></ul>
        </details>
      )}
    </section>
  );
}

export default function Overview({ report, badges, since, isMe, isAside }) {
  const all = [...report.open.items, ...report.issues.items];
  const aside = all.filter(isAside);
  const active = all.filter((item) => !isAside(item));
  const needed = active.filter((item) => item.waiting_on === 'you');
  const others = active.filter((item) => item.waiting_on !== 'you');
  const neededIssues = needed.filter(isIssue).length;
  const earned = badges.data?.badges.filter((badge) => badge.earned) ?? [];
  const list = { report, since };
  return (
    <>
      <div className="lead">
        <div>
          <h1>{headline(report, needed.length - neededIssues, neededIssues, isMe)}</h1>
          <p>{summary(report)}</p>
        </div>
        {earned.length > 0 && (
          <Link className="shelf" to={{ view: 'badges' }}>
            <span>{earned.slice(0, 5).map((badge) => <Medal key={badge.key} badge={badge} size={60} />)}</span>
            {plural(earned.length, 'badge')} <ArrowRightIcon size={16} weight="bold" aria-hidden="true" />
          </Link>
        )}
      </div>
      <div className="split">
        <div className="stack">
          <Group title={isMe ? 'Needs you' : `Needs ${report.user.name}`} urgent items={needed} {...list} />
          <Group title="Waiting on others" items={others.filter((item) => !isIssue(item))} {...list} />
          <Issues items={others.filter(isIssue)} {...list} />
          <Group title="Set aside" items={aside} {...list} />
          {all.length === 0 && (
            <div className="empty">
              <h2>Where to start</h2>
              <p>A good next step is one of the repositories where something was merged before: the rules are known there.</p>
              <Link className="button" to={{ view: 'repositories' }}>See repositories</Link>
            </div>
          )}
        </div>
        <div className="stack">
          {badges.data ? <NextBadge badges={badges.data.badges} /> : !badges.error && <Skeleton rows={2} />}
          <News report={report} since={since} />
        </div>
      </div>
    </>
  );
}
