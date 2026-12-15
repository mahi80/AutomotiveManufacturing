"use client";
// Investigation cases for the open plant (owner, status, D1–D8, history, effectiveness check) and replays of closed
// cases against an answer key, which is how a pilot measures the investigator on the plant's own history.
import { useCallback, useEffect, useState } from "react";
import { createPortal } from "react-dom";

type J = Record<string, any>; // eslint-disable-line @typescript-eslint/no-explicit-any
const btn = "rounded-md px-3 py-1.5 text-sm font-semibold focus-visible:outline focus-visible:outline-2 focus-visible:outline-sky-400 disabled:opacity-50";
const VERDICT: Record<string, string> = { clue: "text-amber-200", clear: "text-slate-400", found: "text-red-200", confirm: "text-red-200", held: "text-emerald-200" };
const STATUS_TONE: Record<string, string> = { closed: "bg-emerald-500/15 text-emerald-200", verifying: "bg-sky-500/15 text-sky-200", corrective_action: "bg-sky-500/15 text-sky-200",
  root_cause: "bg-amber-500/15 text-amber-200", contained: "bg-amber-500/15 text-amber-200", investigating: "bg-slate-700 text-slate-200", open: "bg-slate-700 text-slate-200" };

async function call(url: string, init?: RequestInit) {
  const r = await fetch(url, { credentials: "same-origin", ...init, headers: typeof init?.body === "string" ? { "content-type": "application/json" } : undefined });
  const j = await r.json().catch(() => null);
  if (!r.ok) throw new Error(typeof j?.detail === "string" ? j.detail : `Request failed (${r.status})`);
  return j;
}

export function CasesButton({ plant }: { plant: string }) {
  const [open, setOpen] = useState(false);
  return (
    <>
      <button type="button" onClick={() => setOpen(true)} className="rounded px-2.5 py-1.5 text-[13px] font-semibold text-slate-200 bg-slate-800 hover:bg-slate-700 hover:text-white lg:px-2 lg:py-1 lg:text-xs focus-visible:outline focus-visible:outline-2 focus-visible:outline-sky-400">Cases</button>
      {open && createPortal(<Panel plant={plant} onClose={() => setOpen(false)} />, document.body)}
    </>
  );
}

/** Save a live run as a case (used under the AI investigation's live run). */
export async function saveRunAsCase(plant: string, run: J) {
  return call(`/api/plant/${plant}/cases`, { method: "POST", body: JSON.stringify({ complaint: run.complaint, run }) });
}

function Panel({ plant, onClose }: { plant: string; onClose: () => void }) {
  const [tab, setTab] = useState<"cases" | "replay">("cases");
  const [sel, setSel] = useState<string | null>(null);
  useEffect(() => { const k = (e: KeyboardEvent) => e.key === "Escape" && onClose(); addEventListener("keydown", k); return () => removeEventListener("keydown", k); }, [onClose]);
  return (
    <div className="fixed inset-0 z-[60] flex items-center justify-center bg-slate-950/70 p-3 backdrop-blur-sm" role="dialog" aria-modal="true" aria-label="Cases">
      <div className="flex max-h-[92dvh] w-[min(1120px,100%)] flex-col overflow-hidden rounded-2xl border border-slate-700 bg-slate-950 text-slate-100 shadow-2xl">
        <header className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-800 px-5 py-3">
          <div>
            <h2 className="text-lg font-semibold">Cases</h2>
            <p className="text-[12px] text-slate-400">Each complaint becomes a case: the AI&apos;s run, an owner, the 8D, every change, and an effectiveness check before it closes.</p>
          </div>
          <div className="flex items-center gap-2">
            <div className="flex rounded-lg bg-slate-900 p-0.5" role="tablist">
              {([["cases", "Cases"], ["replay", "Replay closed cases"]] as const).map(([id, l]) => (
                <button key={id} type="button" role="tab" aria-selected={tab === id} onClick={() => setTab(id)} className={`rounded-md px-3 py-1 text-[13px] font-semibold ${tab === id ? "bg-slate-700 text-white" : "text-slate-400 hover:text-slate-200"}`}>{l}</button>
              ))}
            </div>
            <button type="button" onClick={onClose} aria-label="Close" className="rounded-md border border-slate-700 px-2.5 py-1 text-slate-300 hover:text-white">×</button>
          </div>
        </header>
        <div className="twin-scroll min-h-0 flex-1 overflow-y-auto px-5 py-4">
          {tab === "replay" ? <Replay plant={plant} /> : sel ? <Detail plant={plant} id={sel} onBack={() => setSel(null)} /> : <List plant={plant} onOpen={setSel} />}
        </div>
      </div>
    </div>
  );
}

function List({ plant, onOpen }: { plant: string; onOpen: (id: string) => void }) {
  const [cases, setCases] = useState<J[] | null>(null);
  const [comps, setComps] = useState<J[]>([]);
  const [busy, setBusy] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const load = useCallback(() => {
    call(`/api/plant/${plant}/cases`).then((j) => setCases(j.cases)).catch((e) => setErr(e.message));
    call(`/api/plant/${plant}/complaints`).then((j) => setComps(j.complaints)).catch(() => undefined);
  }, [plant]);
  useEffect(() => { load(); }, [load]);
  const open = async (q: string) => {
    setBusy(q); setErr(null);
    try { const c = await call(`/api/plant/${plant}/cases`, { method: "POST", body: JSON.stringify({ complaint: q }) }); onOpen(c.id); } catch (e) { setErr((e as Error).message); }
    setBusy(null);
  };
  const fresh = comps.filter((c) => !c.has_case);
  return (
    <div>
      {err && <p className="mb-3 rounded border border-red-700/60 bg-red-500/10 px-3 py-2 text-sm text-red-200">{err}</p>}
      {fresh.length > 0 && (
        <div className="mb-4 rounded-xl border border-slate-800 bg-slate-900/60 p-3">
          <p className="text-[13px] font-semibold">Complaints without a case</p>
          <ul className="mt-2 space-y-1.5">{fresh.slice(0, 8).map((c) => (
            <li key={c.qmnum} className="flex flex-wrap items-center gap-2 text-[12.5px]">
              <span className="font-semibold text-slate-100">{c.qmnum}</span><span className="text-slate-400">{c.erdat} · {c.kunnr} · batch {c.charg}</span>
              <span className="min-w-0 flex-1 truncate text-slate-300">{c.qmtxt}</span>
              <button type="button" disabled={!!busy} onClick={() => open(c.qmnum)} className={`${btn} bg-sky-500 text-[12.5px] text-slate-950`}>{busy === c.qmnum ? "Investigating…" : "Open a case"}</button>
            </li>))}
          </ul>
          <p className="mt-2 text-[11.5px] text-slate-500">Opening a case runs the investigation on that complaint and drafts the 8D from what it finds.</p>
        </div>
      )}
      {cases === null ? <p className="text-sm text-slate-400">Loading…</p> : cases.length === 0 ? <p className="text-sm text-slate-500">No cases yet.</p> : (
        <div className="twin-scroll overflow-x-auto rounded-lg border border-slate-800">
          <table className="w-full min-w-[720px] text-left text-[12.5px]">
            <thead className="bg-slate-900 text-slate-400"><tr><th className="px-3 py-2 font-medium">Case</th><th className="px-3 py-2 font-medium">Complaint</th><th className="px-3 py-2 font-medium">Status</th><th className="px-3 py-2 font-medium">Owner</th><th className="px-3 py-2 font-medium">Updated</th></tr></thead>
            <tbody>{cases.map((c) => (
              <tr key={c.id} onClick={() => onOpen(c.id)} className="cursor-pointer border-t border-slate-800 hover:bg-slate-900">
                <td className="px-3 py-2"><p className="font-semibold text-slate-100">{c.number}</p><p className="max-w-[340px] truncate text-slate-400">{c.title}</p></td>
                <td className="px-3 py-2 text-slate-300">{c.complaint} · {c.lot}</td>
                <td className="px-3 py-2"><span className={`rounded-full px-2 py-0.5 text-[11px] font-semibold ${STATUS_TONE[c.status]}`}>{c.status_label}</span></td>
                <td className="px-3 py-2 text-slate-300">{c.owner}</td><td className="px-3 py-2 text-slate-400">{c.updated_at}</td>
              </tr>))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

function Detail({ plant, id, onBack }: { plant: string; id: string; onBack: () => void }) {
  const [c, setC] = useState<J | null>(null);
  const [d, setD] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [note, setNote] = useState("");
  const take = (j: J) => { setC(j); setD(j.d); };
  useEffect(() => { call(`/api/plant/${plant}/cases/${id}`).then(take).catch((e) => setErr(e.message)); }, [plant, id]);
  const act = async (what: string, url: string, body?: J) => {
    setBusy(what); setErr(null);
    try { take(await call(url, { method: "POST", body: body ? JSON.stringify(body) : undefined })); setNote(""); } catch (e) { setErr((e as Error).message); }
    setBusy(null);
  };
  if (!c) return <p className="text-sm text-slate-400">{err ?? "Loading…"}</p>;
  const base = `/api/plant/${plant}/cases/${id}`;
  const order = Object.keys(c.statuses);
  const dirty = Object.keys(d).some((k) => d[k] !== c.d[k]);
  const eff = c.effectiveness;
  return (
    <div>
      <button type="button" onClick={onBack} className="text-[12.5px] text-slate-400 underline">← All cases</button>
      <div className="mt-1 flex flex-wrap items-center gap-2">
        <h3 className="text-[17px] font-semibold">{c.number}</h3><span className="text-[14px] text-slate-300">{c.title}</span>
        <span className="text-[12px] text-slate-500">complaint {c.complaint} · batch {c.lot} · owner {c.owner} · opened {c.created_at}</span>
      </div>
      <ol className="mt-3 flex flex-wrap gap-1">{order.map((s, i) => {
        const at = order.indexOf(c.status);
        return (
          <li key={s}><button type="button" disabled={!!busy || s === c.status} onClick={() => act("status", base, { status: s, note })}
            className={`rounded-full border px-2.5 py-1 text-[11.5px] font-semibold ${s === c.status ? "border-sky-400 bg-sky-500/20 text-white" : i < at ? "border-slate-700 text-slate-400" : "border-slate-700 text-slate-300 hover:border-slate-500"}`}>{c.statuses[s]}</button></li>);
      })}</ol>
      {err && <p className="mt-2 rounded border border-red-700/60 bg-red-500/10 px-3 py-2 text-[13px] text-red-100">{err}</p>}
      <div className="mt-3 grid gap-4 lg:grid-cols-[1.25fr_1fr]">
        <div>
          <div className="flex items-center justify-between"><h4 className="text-[14px] font-semibold">8D</h4>
            <button type="button" disabled={!dirty || !!busy} onClick={() => act("save", base, { d })} className={`${btn} bg-sky-500 text-[12.5px] text-slate-950`}>{busy === "save" ? "Saving…" : "Save 8D"}</button></div>
          <div className="mt-2 space-y-2">{Object.entries(c.d_labels).map(([k, l]) => (
            <label key={k} className="block text-[12px] text-slate-400"><span className="font-semibold text-slate-200">{k}</span> {l as string}
              <textarea value={d[k] ?? ""} onChange={(e) => setD({ ...d, [k]: e.target.value })} rows={k === "D4" || k === "D3" ? 3 : 2} className="mt-0.5 block w-full rounded border border-slate-700 bg-slate-950 px-2 py-1.5 text-[12.5px] text-slate-100" />
            </label>))}
          </div>
        </div>
        <div>
          <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-3">
            <div className="flex items-center justify-between"><h4 className="text-[14px] font-semibold">Effectiveness check</h4>
              <button type="button" disabled={!!busy} onClick={() => act("eff", `${base}/effectiveness`)} className={`${btn} border border-slate-600 text-[12.5px]`}>{busy === "eff" ? "Checking…" : "Check now"}</button></div>
            <p className="mt-1 text-[12px] text-slate-400">After the fix, the root-cause tag&apos;s readings must stay inside their limits: at least 5 readings, none outside.</p>
            {eff ? <p className={`mt-2 text-[12.5px] ${eff.passed ? "text-emerald-300" : "text-amber-200"}`}>{eff.passed ? "Passed" : "Not passed"}: {eff.text} <span className="text-slate-500">({eff.tag.split("/").pop()}, checked {eff.checked_at.replace("T", " ")} UTC)</span></p> : <p className="mt-2 text-[12.5px] text-slate-500">Not checked yet. The case cannot close until it passes.</p>}
          </div>
          <div className="mt-3 rounded-xl border border-slate-800 bg-slate-900/60 p-3">
            <div className="flex items-center justify-between"><h4 className="text-[14px] font-semibold">Investigation ({c.run?.mode ?? "—"})</h4>
              <button type="button" disabled={!!busy} onClick={() => act("run", `${base}/run`)} className={`${btn} border border-slate-600 text-[12.5px]`}>{busy === "run" ? "Investigating…" : "Run again"}</button></div>
            <ol className="mt-2 space-y-1">{(c.run?.steps ?? []).map((s: J, i: number) => (
              <li key={i} className="text-[12px]"><span className={`font-semibold ${VERDICT[s.verdict] ?? ""}`}>{s.chip}</span> <span className="text-slate-500">{s.system}:</span> <span className="text-slate-200">{s.text}</span></li>))}
            </ol>
          </div>
          <div className="mt-3 rounded-xl border border-slate-800 bg-slate-900/60 p-3">
            <h4 className="text-[14px] font-semibold">History</h4>
            <div className="mt-1 flex gap-2"><input value={note} onChange={(e) => setNote(e.target.value)} placeholder="Add a note" aria-label="Note" className="min-w-0 flex-1 rounded border border-slate-700 bg-slate-950 px-2 py-1 text-[12.5px]" />
              <button type="button" disabled={!note.trim() || !!busy} onClick={() => act("note", base, { note })} className={`${btn} border border-slate-600 text-[12.5px]`}>Add</button></div>
            <ul className="mt-2 space-y-1">{(c.events ?? []).slice().reverse().map((e: J, i: number) => <li key={i} className="text-[12px]"><span className="text-slate-500">{e.at} · {e.email}</span> <span className="text-slate-200">{e.text}</span></li>)}</ul>
          </div>
        </div>
      </div>
    </div>
  );
}

function Replay({ plant }: { plant: string }) {
  const [res, setRes] = useState<J | null>(null);
  const [hist, setHist] = useState<J[]>([]);
  const [mode, setMode] = useState("rules");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const load = useCallback(() => { call(`/api/plant/${plant}/replays`).then((j) => setHist(j.replays)).catch(() => undefined); }, [plant]);
  useEffect(() => { load(); }, [load]);
  const run = async (file?: File) => {
    setBusy(true); setErr(null);
    const fd = new FormData(); fd.append("mode", mode); if (file) fd.append("file", file);
    try { const r = await fetch(`/api/plant/${plant}/replay`, { method: "POST", body: fd, credentials: "same-origin" }); const j = await r.json(); if (!r.ok) throw new Error(j?.detail ?? "Replay failed"); setRes(j); load(); }
    catch (e) { setErr((e as Error).message); }
    setBusy(false);
  };
  const pct = (v: number) => `${Math.round(v * 100)}%`;
  const s = res?.summary;
  return (
    <div>
      <p className="text-[13px] text-slate-300">Run the investigator on closed cases whose answers you know, and score it: did it find the cause, and the affected batches? A pilot replays 20–30 of the plant&apos;s own closed complaints; the target is the cause right in {pct(0.8)} of cases and {pct(0.9)} of affected batches found.</p>
      <div className="mt-3 flex flex-wrap items-center gap-2">
        <button type="button" disabled={busy} onClick={() => run()} className={`${btn} bg-sky-500 text-slate-950`}>{busy ? "Replaying…" : "Replay with the sample key"}</button>
        <label className={`${btn} cursor-pointer border border-slate-600`}>Upload your answer key
          <input type="file" accept=".csv,.xlsx,.txt" className="hidden" onChange={(e) => { const f = e.target.files?.[0]; if (f) run(f); e.target.value = ""; }} /></label>
        <a href={`/api/plant/${plant}/replay/sample-key`} className="text-[12.5px] text-sky-300 underline">Download the sample key (the format)</a>
        <select value={mode} onChange={(e) => setMode(e.target.value)} aria-label="Investigator" className="rounded border border-slate-700 bg-slate-950 px-2 py-1 text-[12.5px]"><option value="rules">Rule-based investigator (free)</option><option value="ai">AI investigator (uses the model)</option></select>
      </div>
      <p className="mt-1 text-[11.5px] text-slate-500">Key columns: complaint, root station, root tag (optional), affected (batches separated by ; or spaces). Up to 30 cases. The complaints must be in the plant&apos;s records.</p>
      {err && <p className="mt-3 rounded border border-red-700/60 bg-red-500/10 px-3 py-2 text-[13px] text-red-100">{err}</p>}
      {s && (
        <div className="mt-4">
          <div className="grid grid-cols-2 gap-2 sm:grid-cols-5">
            {[["Cases", String(s.cases)], ["Cause right", pct(s.cause_accuracy)], ["Batches found", pct(s.recall)], ["Batches named right", pct(s.precision)], ["Average score", `${s.points}/100`]].map(([k, v]) => (
              <div key={k} className="rounded-lg bg-slate-900 px-3 py-2"><p className="text-[11px] text-slate-500">{k}</p><p className="text-[18px] font-semibold tabular-nums">{v}</p></div>))}
          </div>
          <p className={`mt-2 text-[13px] font-semibold ${s.meets_target ? "text-emerald-300" : "text-amber-200"}`}>{s.meets_target ? "Meets the pilot target." : "Below the pilot target."} Scored against {s.key}.</p>
          <div className="twin-scroll mt-2 overflow-x-auto rounded-lg border border-slate-800">
            <table className="w-full min-w-[720px] text-left text-[12.5px]">
              <thead className="bg-slate-900 text-slate-400"><tr><th className="px-3 py-2 font-medium">Complaint</th><th className="px-3 py-2 font-medium">Expected cause</th><th className="px-3 py-2 font-medium">Found</th><th className="px-3 py-2 font-medium">Batches</th><th className="px-3 py-2 font-medium">Score</th></tr></thead>
              <tbody>{res!.results.map((r: J) => (
                <tr key={r.complaint} className="border-t border-slate-800 align-top">
                  <td className="px-3 py-2 font-semibold">{r.complaint}</td><td className="px-3 py-2 text-slate-300">{r.expected}</td>
                  <td className={`px-3 py-2 ${r.cause_ok ? "text-emerald-300" : "text-red-300"}`}>{r.found}</td>
                  <td className="px-3 py-2 text-slate-300">{pct(r.recall)} found{r.missed.length ? `, missed ${r.missed.join(", ")}` : ""}{r.extra.length ? `; extra ${r.extra.join(", ")}` : ""}</td>
                  <td className="px-3 py-2 tabular-nums">{r.points}</td>
                </tr>))}
              </tbody>
            </table>
          </div>
        </div>
      )}
      {hist.length > 0 && (
        <div className="mt-4"><p className="text-[13px] font-semibold text-slate-300">Earlier replays</p>
          <ul className="mt-1 space-y-1">{hist.map((h) => <li key={h.id} className="text-[12px] text-slate-400">{h.at} · {h.email} · {h.mode} · {h.summary.cases} cases · cause {pct(h.summary.cause_accuracy)} · batches {pct(h.summary.recall)} · {h.summary.key}</li>)}</ul>
        </div>
      )}
    </div>
  );
}
