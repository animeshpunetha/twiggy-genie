import { useEffect, useRef, useState } from "react";

import { request } from "../api.js";
import Icon from "./Icon.jsx";
import ProfileFields from "./ProfileFields.jsx";

export default function Settings({ token, profile, onSave, onClose, onLogOut }) {
  const dialog = useRef(null);
  const [draft, setDraft] = useState(profile);
  const [status, setStatus] = useState(null);

  useEffect(() => {
    dialog.current.showModal();
  }, []);

  async function save(event) {
    event.preventDefault();
    try {
      const saved = await request("/profile", { token, method: "PUT", body: draft });
      onSave(saved);
      setStatus(["Saved.", ...saved.warnings].join(" "));
    } catch (error) {
      setStatus(error.message);
    }
  }

  return (
    <dialog
      ref={dialog}
      onClose={onClose}
      className="m-auto w-[min(32rem,calc(100%-2rem))] rounded-3xl bg-page p-6 shadow-2xl backdrop:bg-ink/40 sm:p-8"
    >
      <div className="flex items-center justify-between">
        <h2 className="text-xl font-semibold tracking-tight">Your profile</h2>
        <button className="button-plain -mr-3" aria-label="Close" onClick={() => dialog.current.close()}>
          <Icon name="close" />
        </button>
      </div>

      <form className="mt-5 space-y-5" onSubmit={save}>
        <ProfileFields profile={draft} onChange={setDraft} />
        <button className="button w-full">Save profile</button>
        {status && <p role="status" className="text-sm text-muted">{status}</p>}
      </form>

      <section className="mt-8 border-t border-line pt-6">
        <h3 className="font-semibold">Use Twiggy from Claude, Cursor or another assistant</h3>
        <p className="mt-1 text-sm text-muted">
          Add this MCP server with your token. Anyone with the token can order as you, so keep it
          private. It works for 30 days from when you logged in.
        </p>
        <div className="mt-4 divide-y divide-line rounded-2xl border border-line">
          <CopyRow name="Server" value={`${location.origin}/mcp`} shown={`${location.origin}/mcp`} />
          <CopyRow name="Token" value={token} shown={`••••••••${token.slice(-6)}`} />
        </div>
      </section>

      <button className="button-plain mt-5 -ml-3 text-chilli" onClick={onLogOut}>
        Log out
      </button>
    </dialog>
  );
}

function CopyRow({ name, value, shown }) {
  const [copied, setCopied] = useState(false);

  async function copy() {
    await navigator.clipboard.writeText(value);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  }

  return (
    <div className="flex items-center gap-3 py-1 pr-1 pl-4">
      <span className="w-12 shrink-0 text-sm font-medium">{name}</span>
      <code className="min-w-0 flex-1 truncate text-sm text-muted">{shown}</code>
      <button className="button-plain" onClick={copy}>
        {copied ? "Copied" : "Copy"}
      </button>
    </div>
  );
}
