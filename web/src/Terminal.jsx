import { CheckIcon } from '@phosphor-icons/react/dist/csr/Check';
import { CopyIcon } from '@phosphor-icons/react/dist/csr/Copy';
import { useState } from 'react';

const COMMAND = 'uvx --from git+https://github.com/Krish231204/pr-tracker pr-tracker';

export default function Terminal() {
  const [copied, setCopied] = useState(false);

  async function copy() {
    await navigator.clipboard.writeText(COMMAND);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  }

  return (
    <section className="terminal">
      <h2>Also in your terminal</h2>
      <div className="command">
        <code>{COMMAND}</code>
        <button type="button" onClick={copy}>{copied ? <CheckIcon size={18} weight="bold" /> : <CopyIcon size={18} weight="bold" />}{copied ? 'Copied' : 'Copy'}</button>
      </div>
    </section>
  );
}
