"use client";
// The workspace's team: its name, who is in it and with which roles, invitations, and (for admins) the activity log.
import { useCallback, useEffect, useState } from "react";
import { createPortal } from "react-dom";

type J = Record<string, any>; // eslint-disable-line @typescript-eslint/no-explicit-any
const ink = "text-[#14181d]", muted = "text-[#6b737d]";
const btnDark = "rounded-lg bg-[#14181d] px-4 py-2 text-[14px] font-semibold text-white hover:bg-[#2a313a] disabled:opacity-50";
const ROLE_LABEL: Record<string, string> = { admin: "Admin", quality: "Quality sign-off", design: "Design sign-off", manufacturing: "Manufacturing sign-off", member: "Member", viewer: "Viewer" };

async function call(url: string, init?: RequestInit) {
  const r = await fetch(url, { credentials: "same-origin", ...init, headers: typeof init?.body === "string" ? { "content-type": "application/json" } : undefined });
  const j = await r.json().catch(() => null);
  if (!r.ok) throw new Error(typeof j?.detail === "string" ? j.detail : `Request failed (${r.status})`);
  return j;
}

export function TeamButton() {
  const [open, setOpen] = useState(false);
  return (
    <>
      <button type="button" onClick={() => setOpen(true)} className="text-[13px] font-semibold text-[#4a525c] underline decoration-[#c9ced5] underline-offset-4 hover:text-[#14181d]">Team and roles</button>
      {open && createPortal(<Panel onClose={() => setOpen(false)} />, document.body)}
    </>
  );
}

function Panel({ onClose }: { onClose: () => void }) {
  const [d, setD] = useState<J | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [msg, setMsg] = useState<string | null>(null);
  const [email, setEmail] = useState("");
  const [roles, setRoles] = useState<string[]>(["member"]);
  const [name, setName] = useState("");
  const load = useCallback(() => { call("/api/team").then((j) => { setD(j); setName(j.name); }).catch((e) => setErr(e.message)); }, []);
  useEffect(() => { load(); }, [load]);
  useEffect(() => { const k = (e: KeyboardEvent) => e.key === "Escape" && onClose(); addEventListener("keydown", k); return () => removeEventListener("keydown", k); }, [onClose]);
  const admin = d?.me.roles.includes("admin");
  const run = async (fn: () => Promise<string | void>) => { setErr(null); setMsg(null); try { const m = await fn(); if (m) setMsg(m); load(); } catch (e) { setErr((e as Error).message); } };
  const toggle = (list: string[], r: string) => (list.includes(r) ? list.filter((x) => x !== r) : [...list, r]);
  return (
    <div className="fixed inset-0 z-[60] flex items-center justify-center bg-[#14181d]/60 p-3" role="dialog" aria-modal="true" aria-label="Team and roles">
      <div className="flex max-h-[92dvh] w-[min(900px,100%)] flex-col overflow-hidden rounded-2xl bg-[#f6f7f9] shadow-2xl">
        <header className="flex items-start justify-between gap-3 border-b border-[#d9dde2] bg-white px-5 py-3">
          <div>
            <h2 className={`text-lg font-semibold ${ink}`}>Team and roles</h2>
            <p className={`text-[13px] ${muted}`}>Who can see and change this workspace. Sign-offs need the matching role; viewers can look but not change.</p>
          </div>
          <button type="button" onClick={onClose} aria-label="Close" className="rounded-md border border-[#c9ced5] px-2.5 py-1 text-[#4a525c]">×</button>
        </header>
        <div className="min-h-0 flex-1 overflow-y-auto px-5 py-4">
          {err && <p className="mb-3 rounded-lg border border-red-300 bg-red-50 px-3 py-2 text-[13.5px] text-red-800">{err}</p>}
          {msg && <p className="mb-3 rounded-lg border border-emerald-300 bg-emerald-50 px-3 py-2 text-[13.5px] text-emerald-900">{msg}</p>}
          {d && (
            <>
              <div className="flex flex-wrap items-end gap-2">
                <label className={`text-[13px] font-medium ${muted}`}>Workspace name
                  <input value={name} disabled={!admin} onChange={(e) => setName(e.target.value)} className="mt-1 block w-72 rounded-md border border-[#c9ced5] bg-white px-2.5 py-1.5 text-[14px] text-[#14181d]" /></label>
                {admin && <button type="button" onClick={() => run(async () => { await call("/api/team/name", { method: "POST", body: JSON.stringify({ name }) }); return "Workspace renamed."; })} className={btnDark}>Save name</button>}
                <span className={`text-[12.5px] ${muted}`}>id {d.workspace} · you: {d.me.email ?? "local"} ({d.me.roles.map((r: string) => ROLE_LABEL[r] ?? r).join(", ")})</span>
              </div>
              <div className="mt-4 overflow-x-auto rounded-xl border border-[#d9dde2] bg-white">
                <table className="w-full min-w-[640px] text-left text-[13px]">
                  <thead className={`bg-[#f0f2f4] ${muted}`}><tr><th className="px-3 py-2 font-medium">Member</th>{d.roles.map((r: string) => <th key={r} className="px-2 py-2 text-center font-medium">{ROLE_LABEL[r]}</th>)}{admin && <th />}</tr></thead>
                  <tbody>{d.members.map((m: J) => (
                    <tr key={m.email} className="border-t border-[#e6e9ec]">
                      <td className="px-3 py-2"><p className={`font-semibold ${ink}`}>{m.email}</p><p className={`text-[11.5px] ${muted}`}>since {m.since} · {m.invited_by === "sign-in" ? "joined by signing in" : `invited by ${m.invited_by}`}</p></td>
                      {d.roles.map((r: string) => (
                        <td key={r} className="px-2 py-2 text-center"><input type="checkbox" aria-label={`${m.email} ${ROLE_LABEL[r]}`} checked={m.roles.includes(r)} disabled={!admin}
                          onChange={() => run(async () => { await call("/api/team/member", { method: "POST", body: JSON.stringify({ email: m.email, roles: toggle(m.roles, r) }) }); })} /></td>
                      ))}
                      {admin && <td className="px-2 py-2 text-right"><button type="button" onClick={() => { if (window.confirm(`Remove ${m.email} from the workspace?`)) run(async () => { await call(`/api/team/member?email=${encodeURIComponent(m.email)}`, { method: "DELETE" }); }); }} className="text-[12.5px] text-[#b42318] underline">Remove</button></td>}
                    </tr>))}
                  </tbody>
                </table>
              </div>
              {admin && (
                <div className="mt-4 rounded-xl border border-[#d9dde2] bg-white p-3">
                  <p className={`text-[14px] font-semibold ${ink}`}>Invite someone</p>
                  <p className={`text-[12.5px] ${muted}`}>Any address works, also from a supplier or a consultant. They sign in with Google or Microsoft using it and land in this workspace.</p>
                  <div className="mt-2 flex flex-wrap items-center gap-3">
                    <input value={email} onChange={(e) => setEmail(e.target.value)} placeholder="name@company.com" aria-label="Email to invite" className="w-64 rounded-md border border-[#c9ced5] px-2.5 py-1.5 text-[14px]" />
                    {d.roles.map((r: string) => <label key={r} className="flex items-center gap-1 text-[12.5px] text-[#2b3138]"><input type="checkbox" checked={roles.includes(r)} onChange={() => setRoles(toggle(roles, r))} />{ROLE_LABEL[r]}</label>)}
                    <button type="button" onClick={() => run(async () => { const j = await call("/api/team/invite", { method: "POST", body: JSON.stringify({ email, roles }) }); setEmail(""); return `Invited ${j.email}. ${j.note} ${j.link}`; })} className={btnDark}>Invite</button>
                  </div>
                </div>
              )}
              {admin && d.activity && (
                <details className="mt-4" open>
                  <summary className={`cursor-pointer text-[14px] font-semibold ${ink}`}>Activity ({d.activity.length} latest)</summary>
                  <div className="mt-2 max-h-[34dvh] overflow-auto rounded-xl border border-[#d9dde2] bg-white">
                    <table className="w-full text-left text-[12px] text-[#14181d]"><tbody>{d.activity.map((a: J, i: number) => (
                      <tr key={i} className="border-t border-[#eef0f2]"><td className={`whitespace-nowrap px-2 py-1 ${muted}`}>{a.at}</td><td className="px-2 py-1">{a.email}</td><td className="px-2 py-1 font-mono">{a.method}</td>
                        <td className="max-w-[340px] truncate px-2 py-1 font-mono" title={a.path}>{a.path}</td><td className={`px-2 py-1 ${a.status >= 400 ? "text-[#b42318]" : "text-emerald-700"}`}>{a.status}</td></tr>))}
                    </tbody></table>
                  </div>
                </details>
              )}
            </>
          )}
        </div>
      </div>
    </div>
  );
}
