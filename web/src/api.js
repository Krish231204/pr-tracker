import { useCallback, useEffect, useSyncExternalStore } from 'react';

const answers = new Map(); // so that going back shows the last view at once
const listeners = new Set();

function publish(path, answer) {
  if (answer) answers.set(path, answer);
  else answers.delete(path);
  listeners.forEach((listener) => listener());
}

const waiting = new Set();

async function load(path) {
  if (answers.has(path) || waiting.has(path)) return;
  waiting.add(path);
  try {
    const response = await fetch(path);
    const data = await response.json();
    publish(path, response.ok ? { data } : { error: data.error, wrong: response.status < 500 });
  } catch {
    publish(path, { error: 'This did not load. Check your connection and try again.' });
  } finally {
    waiting.delete(path);
  }
}

function subscribe(listener) {
  listeners.add(listener);
  return () => listeners.delete(listener);
}

// Ask the server. Returns { data }, { error, wrong } (where `wrong` means that asking again won't help) or, while it is loading, an empty object.
export function useApi(name, params) {
  const path = params && `/api/${name}?${new URLSearchParams(params)}`;
  const answer = useSyncExternalStore(subscribe, () => answers.get(path));
  useEffect(() => {
    if (path) load(path);
  }, [path]);
  const retry = useCallback(() => {
    publish(path, null);
    load(path);
  }, [path]);
  return { ...answer, retry };
}
