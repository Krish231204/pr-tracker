// Small pieces that several views use.
import { ArrowSquareOutIcon } from '@phosphor-icons/react/dist/csr/ArrowSquareOut';
import { CaretRightIcon } from '@phosphor-icons/react/dist/csr/CaretRight';
import DOMPurify from 'dompurify';
import { useMemo, useState } from 'react';
import { Link } from './address.jsx';
import { reached } from './badges.js';
import { describeStep, plural, timeAgo } from './phrases.js';

export function Avatar({ src, size = 24, square = false }) {
  if (!src) return <span className="avatar" style={{ width: size, height: size }} />;
  return <img className={square ? 'avatar square' : 'avatar'} src={src} alt="" width={size} height={size} loading="lazy" />;
}

export function External({ href, children, className }) {
  return (
    <a className={`external ${className ?? ''}`} href={href} target="_blank" rel="noopener noreferrer">
      {children}{'\u2060'}<ArrowSquareOutIcon size={16} aria-label="(opens in a new tab)" />
    </a>
  );
}

export function Time({ at }) {
  return <time dateTime={at} title={new Date(at).toLocaleString('en')}>{timeAgo(at)}</time>;
}

export function Problem({ text, retry, children }) {
  return (
    <div className="problem" role="alert">
      <p>{text}</p>
      {retry && <button type="button" className="quiet" onClick={retry}>Try again</button>}
      {children}
    </div>
  );
}

export function Skeleton({ rows = 4 }) {
  return (
    <div className="skeleton" role="status" aria-label="Loading">
      {Array.from({ length: rows }, (_, index) => <span key={index} />)}
      <p>Still asking GitHub. This can take ten seconds for a busy account.</p>
    </div>
  );
}

// Titles on GitHub may hold `code`.
export function Title({ text }) {
  return text.split(/`([^`]+)`/).map((part, index) => (index % 2 ? <code key={index}>{part}</code> : part));
}

// A GitHub achievement, with a ring that shows how far away the next one is.
export function Medal({ badge, size = 72, ring = false }) {
  const [broken, setBroken] = useState(false);
  const share = ring && badge.next && badge.count !== null ? Math.min(reached(badge) / badge.next, 1) : null;
  const classes = ['medal', ring && 'ringed', !badge.earned && 'missing'].filter(Boolean).join(' ');
  return (
    <span className={classes} style={{ width: size, height: size }}>
      {ring && (
        <svg viewBox="0 0 100 100" aria-hidden="true">
          <circle cx="50" cy="50" r="47" />
          {share > 0 && <circle className="done" cx="50" cy="50" r="47" pathLength="100" strokeDasharray={`${share * 100} 100`} />}
        </svg>
      )}
      {broken ? <b aria-hidden="true">{badge.name[0]}</b>
        : <img src={badge.image} alt="" onError={() => setBroken(true)} />}
    </span>
  );
}

// A pull request or an issue in a list.
export function PullRow({ pull, avatar, fresh, view = 'pull' }) {
  return (
    <li>
      <Link className="row" to={{ view, repo: pull.repository, number: pull.number }}>
        <Avatar src={avatar} size={36} square />
        <span className="row-text">
          <span className="row-title"><Title text={pull.title} />{fresh && <em className="tag">New</em>}</span>
          <span className="row-more">{pull.repository} {view === 'issue' && 'issue '}#{pull.number}</span>
          <span className="row-step">{describeStep(pull)}</span>
        </span>
        <span className="row-days">{pull.days === 0 ? 'today' : plural(pull.days, 'day')}</span>
        <CaretRightIcon size={16} weight="bold" aria-hidden="true" />
      </Link>
    </li>
  );
}

const CLEANING = {
  USE_PROFILES: { html: true },
  FORBID_TAGS: ['style', 'form', 'button', 'textarea', 'select', 'video', 'audio'],
  FORBID_ATTR: ['style', 'class', 'id', 'name'],
};

// Text that other people wrote on GitHub. GitHub cleans it already; cleaning it again costs little.
export function Written({ html }) {
  const clean = useMemo(() => {
    const body = DOMPurify.sanitize(html, { ...CLEANING, RETURN_DOM: true });
    body.querySelectorAll('a[href]').forEach((link) => {
      link.target = '_blank';
      link.rel = 'noopener noreferrer';
    });
    body.querySelectorAll('img').forEach((image) => { image.loading = 'lazy'; });
    return body.innerHTML;
  }, [html]);
  return <div className="written" dangerouslySetInnerHTML={{ __html: clean }} />;
}
