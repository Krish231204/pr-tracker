import { useState } from 'react';
import { describeStep } from './phrases.js';
import { useBall } from './useBall.js';

const VISIBLE = 5;

function PullRequest({ pr, onPoint }) {
  const point = (event) => onPoint(event.currentTarget.querySelector('.spot'));
  return (
    <li className="pr" onPointerEnter={point} onFocus={point}>
      <span className="spot" />
      <div className="pr-main">
        <p className="pr-repo">
          <img src={`https://github.com/${pr.repository.split('/')[0]}.png?size=48`} alt="" width="20" height="20" loading="lazy" />
          {pr.repository} <span>#{pr.number}</span>
        </p>
        <h3><a href={pr.url}>{pr.title}</a></h3>
        <p className="pr-step">
          {pr.people.slice(0, 3).map((login) => (
            <img key={login} src={`https://github.com/${login}.png?size=48`} alt="" width="22" height="22" loading="lazy" />
          ))}
          <span>{describeStep(pr)}</span>
        </p>
      </div>
      <p className="pr-days">{pr.days === 0 ? <b className="today">today</b> : <><b>{pr.days}</b>{pr.days === 1 ? 'day' : 'days'}</>}</p>
    </li>
  );
}

function Half({ name, title, avatar, items, empty, onPoint }) {
  const [showAll, setShowAll] = useState(false);
  const visible = showAll ? items : items.slice(0, VISIBLE);
  return (
    <section className={`half ${name} ${items.length ? '' : 'is-empty'}`} aria-label={title}>
      <header>
        {avatar && <img src={avatar} alt="" width="28" height="28" />}
        <h2>{title}</h2>
        {items.length > 0 && <span className="count">{items.length}</span>}
      </header>
      {items.length > 0
        ? <ul>{visible.map((pr) => <PullRequest key={pr.url} pr={pr} onPoint={onPoint} />)}</ul>
        : <p className="empty"><span className="spot" />{empty}</p>}
      <footer>
        {items.length > visible.length && <button type="button" onClick={() => setShowAll(true)}>Show all {items.length}</button>}
      </footer>
    </section>
  );
}

const TARGETS = { you: '.you .spot', maintainer: '.them .spot', CI: '.air .spot' };

export default function Court({ report, side, loading }) {
  const { courtRef, ballRef, rollTo } = useBall(loading, TARGETS[side] ?? null);
  const items = report?.open.items ?? [];
  const [yours, theirs, running] = ['you', 'maintainer', 'CI'].map((who) => items.filter((pr) => pr.waiting_on === who));
  const goBack = () => {
    const home = side && courtRef.current.querySelector(TARGETS[side]);
    if (home) rollTo(home);
  };

  return (
    <div className="court" ref={courtRef} onPointerLeave={goBack} aria-busy={loading}>
      <Half name="you" title={report?.user.name ?? ' '} avatar={report?.user.avatar} items={yours} onPoint={rollTo}
        empty={report && items.length > 0 ? `Nothing waits on ${report.user.name}.` : ''} />
      <div className="net" aria-hidden="true" />
      <Half name="them" title={report ? 'Maintainers' : ' '} items={theirs} onPoint={rollTo}
        empty={report && items.length > 0 ? 'Nothing waits on a maintainer.' : ''} />
      {running.length > 0 && (
        <section className="air" aria-label="In the air">
          <header><h2>In the air</h2><span>Checks are still running</span></header>
          <ul>{running.map((pr) => <PullRequest key={pr.url} pr={pr} onPoint={rollTo} />)}</ul>
        </section>
      )}
      <div className="ball" ref={ballRef} aria-hidden="true">
        <span className="ball-shadow" />
        <img className="ball-body" src="/ball.svg" alt="" width="30" height="30" />
      </div>
    </div>
  );
}
