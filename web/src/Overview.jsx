import { ArrowRightIcon } from '@phosphor-icons/react/dist/csr/ArrowRight';
import { GitMergeIcon } from '@phosphor-icons/react/dist/csr/GitMerge';
import { Link } from './address.jsx';
import { chooseNext, summarizeNext } from './badges.js';
import { Avatar, Medal, PullRow, Skeleton, Time, Title } from './parts.jsx';
import { plural } from './phrases.js';

function headline({ user, open }, needed, isMe) {
  if (open.total === 0) return 'No open pull requests';
  const who = isMe ? 'you' : user.name;
  if (needed === 0) return `Nothing needs ${who} right now`;
  return `${plural(needed, 'pull request')} ${needed === 1 ? 'needs' : 'need'} ${who}`;
}

function summary({ open, merged, repositories }) {
  const parts = [];
  if (open.total > 0) parts.push(`${open.total} open${open.items.length < open.total ? `, the latest ${open.items.length} are shown` : ''}`);
  if (merged.total > 0) parts.push(`${merged.total} merged in other people’s projects`);
  if (parts.length === 0) return 'Pull requests in other people’s projects show up here.';
  return `${parts.join(' and ')}, across ${plural(Object.keys(repositories).length, 'repository', 'repositories')}.`;
}

const SAID = {
  approved: 'approved', changes_requested: 'asked for changes on', commented: 'reviewed', dismissed: 'reviewed',
  comment: 'commented on', code: 'commented on the code of',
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
            {item.kind === 'merged' ? <span className="merged-mark"><GitMergeIcon size={16} weight="bold" /></span> : <Avatar src={item.author.avatar} size={28} />}
            <div>
              <Link to={{ view: 'pull', repo: item.repository, number: item.number }}>
                <b>{item.author.login}</b> {item.kind === 'merged' ? 'merged' : SAID[item.kind]} <Title text={item.title} />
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

function Pulls({ title, pulls, report, since, urgent }) {
  if (pulls.length === 0) return null;
  const fresh = (pull) => since !== null && report.activity.some((item) => (
    item.repository === pull.repository && item.number === pull.number && new Date(item.at) > since));
  return (
    <section>
      <h2>{title}</h2>
      <ul className={urgent ? 'card rows urgent' : 'card rows'}>
        {pulls.map((pull) => (
          <PullRow key={`${pull.repository}${pull.number}`} pull={pull} fresh={fresh(pull)}
            avatar={report.repositories[pull.repository].avatar} />
        ))}
      </ul>
    </section>
  );
}

export default function Overview({ report, badges, since, isMe, isAside }) {
  const pulls = report.open.items;
  const aside = pulls.filter(isAside);
  const active = pulls.filter((pull) => !isAside(pull));
  const mine = active.filter((pull) => pull.waiting_on === 'you');
  const others = active.filter((pull) => pull.waiting_on !== 'you');
  const earned = badges.data?.badges.filter((badge) => badge.earned) ?? [];
  return (
    <>
      <div className="lead">
        <div>
          <h1>{headline(report, mine.length, isMe)}</h1>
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
          <Pulls title={isMe ? 'Needs you' : `Needs ${report.user.name}`} urgent pulls={mine} report={report} since={since} />
          <Pulls title="Waiting on others" pulls={others} report={report} since={since} />
          <Pulls title="Set aside" pulls={aside} report={report} since={since} />
          {pulls.length === 0 && (
            <div className="empty">
              <h2>Nothing is open</h2>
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
