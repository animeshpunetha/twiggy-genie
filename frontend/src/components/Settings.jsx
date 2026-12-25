import { useEffect, useRef, useState } from "react";

import { request } from "../api.js";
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
      className="m-auto w-[min(34rem,calc(100%-2rem))] rounded-2xl bg-page p-6 backdrop:bg-ink/50"
    >
      <div className="flex items-center justify-between">
        <h2 className="text-xl font-bold">Your profile</h2>
        <button className="button-quiet px-3 py-2 text-sm" onClick={() => dialog.current.close()}>
          Close
        </button>
      </div>

      <form className="mt-4 space-y-4" onSubmit={save}>
        <ProfileFields profile={draft} onChange={setDraft} />
        <button className="button w-full">Save profile</button>
        {status && <p role="status">{status}</p>}
      </form>

      <section className="mt-6 border-t border-line pt-5">
        <h3 className="font-bold">Use Twiggy from Claude, Cursor or another assistant</h3>
        <p className="mt-1 text-sm text-muted">
          Add this MCP server with your token. Anyone with the token can order as you, so keep it
          private. It works for 30 days from when you logged in.
        </p>
        <CopyRow name="Server" value={`${location.origin}/mcp`} shown={`${location.origin}/mcp`} />
        <CopyRow name="Token" value={token} shown={`••••••••${token.slice(-6)}`} />
      </section>

      <button className="mt-5 py-2 font-semibold text-chilli underline underline-offset-4" onClick={onLogOut}>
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
    <div className="mt-3 flex items-center gap-3">
      <span className="w-14 shrink-0 text-sm font-semibold">{name}</span>
      <code className="min-w-0 flex-1 truncate text-sm">{shown}</code>
      <button className="button-quiet px-3 py-1.5 text-sm" onClick={copy}>
        {copied ? "Copied" : "Copy"}
      </button>
    </div>
  );
}
