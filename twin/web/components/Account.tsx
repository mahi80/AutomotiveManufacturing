"use client";

// Who is signed in, and the way out. Hidden when the twin runs without the sign-in service (local preview).
import { useEffect, useState } from "react";

let cached: { email: string | null; name: string | null; workspace?: string | null; workspace_name?: string | null; roles?: string[] } | null = null;

export default function Account({ className = "" }: { className?: string }) {
  const [me, setMe] = useState(cached);
  useEffect(() => {
    if (cached) return;
    fetch("/api/me", { credentials: "same-origin" })
      .then((r) => (r.ok && !r.redirected ? r.json() : null))
      .then((j) => { if (j?.email) { cached = j; setMe(j); } })
      .catch(() => {});
  }, []);
  if (!me?.email) return null;
  return (
    <div className={`pointer-events-auto flex items-center gap-2 rounded-full border border-slate-700 bg-slate-950/90 py-1 pl-3 pr-1 text-xs backdrop-blur ${className}`}>
      <span className="max-w-[16ch] truncate text-slate-300 sm:max-w-[28ch]" title={`${me.email} · workspace ${me.workspace_name ?? me.workspace ?? ""} · ${(me.roles ?? []).join(", ")}`}>{me.name || me.email}</span>
      {me.workspace && <span className="hidden rounded-full bg-slate-800 px-2 py-0.5 text-[11px] text-slate-300 sm:inline" title="Your organisation's workspace: what you upload, import and build is visible only here">{me.workspace_name ?? me.workspace}</span>}
      <a href="/logout" className="rounded-full bg-slate-800 px-2.5 py-1 font-semibold text-slate-100 hover:bg-slate-700 focus-visible:outline focus-visible:outline-2 focus-visible:outline-sky-400">Sign out</a>
    </div>
  );
}
