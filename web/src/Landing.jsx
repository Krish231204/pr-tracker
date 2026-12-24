import { useId, useState } from 'react';
import { Link, useAddress } from './address.jsx';
import { remember } from './storage.js';

export const EXAMPLE = 'Krish231204';

export function UserForm({ label, button, own = false }) {
  const { go } = useAddress();
  const [value, setValue] = useState('');
  const id = useId();
  function onSubmit(event) {
    event.preventDefault();
    const user = value.trim().replace(/^@/, '').replace(/^https?:\/\/github\.com\//, '').replace(/\/$/, '');
    if (!user) return;
    if (own) remember('user', user);
    go({ user, view: 'overview' });
  }
  return (
    <form onSubmit={onSubmit}>
      <label htmlFor={id}>{label}</label>
      <div className="field">
        <input id={id} value={value} onChange={(event) => setValue(event.target.value)} maxLength={80} required
          autoComplete="off" autoCapitalize="none" spellCheck="false" />
        <button type="submit" className="button">{button}</button>
      </div>
    </form>
  );
}

export default function Landing() {
  return (
    <main className="landing">
      <div>
        <h1>Keep up with your open-source work</h1>
        <p>See which pull requests need you, what each repository asks for, and which GitHub badge you can get next.</p>
        <UserForm label="Your GitHub username" button="Show my work" own />
        <p><Link to={{ user: EXAMPLE, view: 'overview' }}>Look at an example first</Link></p>
      </div>
      <picture>
        <source srcSet="/overview-dark.webp" media="(prefers-color-scheme: dark)" />
        <img src="/overview-light.webp" alt="The overview: open pull requests on the left, the next badge and the latest news on the right" width="1280" height="960" />
      </picture>
    </main>
  );
}
