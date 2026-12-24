// The address of the page holds everything that is shown, so every view can be shared and the back button works:
// ?user=ana, ?user=ana&view=badges, ?user=ana&repo=owner/name, ?user=ana&pr=owner/name/12
import { createContext, useCallback, useContext, useEffect, useState } from 'react';
import { recall } from './storage.js';

const Address = createContext(null);

function read() {
  const params = new URLSearchParams(window.location.search);
  const pr = /^([^/]+\/[^/]+)\/(\d+)$/.exec(params.get('pr') ?? '');
  const repo = params.get('repo');
  const base = { user: params.get('user') || recall('user') || '' };
  if (pr) return { ...base, view: 'pull', repo: pr[1], number: Number(pr[2]) };
  if (repo) return { ...base, view: 'repository', repo };
  const view = params.get('view');
  return { ...base, view: ['badges', 'repositories'].includes(view) ? view : 'overview' };
}

function write({ user, view, repo, number }) {
  const parts = [];
  if (user) parts.push(`user=${encodeURIComponent(user)}`);
  if (view === 'pull') parts.push(`pr=${repo}/${number}`);
  else if (view === 'repository') parts.push(`repo=${repo}`);
  else if (view !== 'overview') parts.push(`view=${view}`);
  return parts.length ? `/?${parts.join('&')}` : '/';
}

export function AddressProvider({ children }) {
  const [address, setAddress] = useState(read);
  const go = useCallback((next) => {
    window.history.pushState(null, '', write(next));
    window.scrollTo(0, 0);
    setAddress(next);
  }, []);
  useEffect(() => {
    const onBack = () => setAddress(read());
    window.addEventListener('popstate', onBack);
    return () => window.removeEventListener('popstate', onBack);
  }, []);
  return <Address value={{ address, go }}>{children}</Address>;
}

export const useAddress = () => useContext(Address);

// A link to another view for the same user. It is a real link, so it can be opened in a new tab.
export function Link({ to, children, ...props }) {
  const { address, go } = useAddress();
  const next = { user: address.user, ...to };
  function onClick(event) {
    if (event.metaKey || event.ctrlKey || event.shiftKey || event.button !== 0) return;
    event.preventDefault();
    go(next);
  }
  return <a href={write(next)} onClick={onClick} {...props}>{children}</a>;
}
