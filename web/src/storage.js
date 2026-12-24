// What the browser remembers. Nothing of this is sent anywhere.
import { useCallback, useState } from 'react';

export function recall(key) {
  try {
    return JSON.parse(window.localStorage.getItem(`pr-tracker:${key}`));
  } catch {
    return null; // storage is blocked, or holds something unexpected
  }
}

export function remember(key, value) {
  try {
    window.localStorage.setItem(`pr-tracker:${key}`, JSON.stringify(value));
  } catch {
    // without storage the page still works, it only forgets
  }
}

const PAUSE = 30 * 60 * 1000; // coming back sooner than this still counts as the same visit

// Note that the page of this user is open, and return when it was open the time before (or null).
export function startVisit(login) {
  const key = `visit:${login.toLowerCase()}`;
  const now = Date.now();
  let { previous = null, current = null } = recall(key) ?? {};
  if (current === null || now - current > PAUSE) previous = current;
  current = now;
  remember(key, { previous, current });
  return previous;
}

const fingerprint = (pull) => [pull.updated, pull.step, ...(pull.failing ?? [])].join('|');

// Pull requests and issues can be set aside. They come back as soon as something about them changes.
export function useAside(login) {
  const key = `aside:${login.toLowerCase()}`;
  const [aside, setAside] = useState(() => recall(key) ?? {});
  const name = (pull) => `${pull.repository}#${pull.number}`;
  const isAside = useCallback((pull) => aside[name(pull)] === fingerprint(pull), [aside]);
  const toggle = useCallback((pull) => {
    const next = { ...recall(key) };
    if (next[name(pull)] === fingerprint(pull)) delete next[name(pull)];
    else next[name(pull)] = fingerprint(pull);
    remember(key, next);
    setAside(next);
  }, [key]);
  return [isAside, toggle];
}
