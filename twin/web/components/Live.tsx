"use client";

// The live feed: issues detected from Ignition tag history and SAP records, the "Issue detected"
// pop-up on the 3D twin, the investigation result and the plant assistant. All of it comes from the
// investigation service; the twin's own simulated story views are unchanged.

import { useEffect, useRef, useState, type ReactNode } from "react";
import { usePlant, useTwin } from "@/lib/store";
import type { Investigation, Issue } from "@/lib/live";

const H3 = ({ children }: { children: ReactNode }) => <h3 className="mt-4 text-[13px] font-semibold text-slate-200">{children}</h3>;
const btn = "rounded-md px-3 py-1.5 text-sm font-semibold focus-visible:outline focus-visible:outline-2 focus-visible:outline-sky-400 disabled:opacity-50";
const STATUS: Record<string, string> = {
  confirmed: "bg-red-500 text-white", eliminated: "bg-slate-600 text-slate-100", open: "bg-amber-500 text-slate-950",
};
const when = (t: string | null) => (t ? new Date(t.replace(" ", "T")).toLocaleString([], { day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit" }) : "");

function Lots({ lots }: { lots: Issue["lots"] }) {
  const held = lots.filter((l) => l.status === "in plant"), shipped = lots.filter((l) => l.status === "shipped");
  return (
    <div className="mt-2 grid grid-cols-2 gap-2 text-[13px]">
      <div className="rounded border border-sky-700/60 bg-sky-500/10 px-2.5 py-2">
        <p className="text-xs font-semibold text-sky-300">Hold in plant · {held.length}</p>
        <p className="mt-0.5 text-slate-200">{held.map((l) => l.batch_id).join(", ") || "none"}</p>
      </div>
      <div className="rounded border border-red-700/60 bg-red-500/10 px-2.5 py-2">
        <p className="text-xs font-semibold text-red-300">Already shipped · {shipped.length}</p>
        <p className="mt-0.5 text-slate-200">{shipped.map((l) => `${l.batch_id}${l.customer_id ? ` → ${l.customer_id}` : ""}`).join(", ") || "none"}</p>
      </div>
    </div>
  );
}

/** Pop-up over the scene when a station with a detected issue is clicked. */
export function IssuePopup() {
  const issues = useTwin((s) => s.issues);
  const id = useTwin((s) => s.popup);
  const open = useTwin((s) => s.openIssue);
  const investigate = useTwin((s) => s.investigate);
  const ask = useTwin((s) => s.ask);
  const busy = useTwin((s) => s.investigating);
  const issue = issues.find((i) => i.id === id);
  if (!issue) return null;
  const complaint = issue.complaints[0];
  return (
    <div role="dialog" aria-label="Issue detected" className="absolute right-3 top-[7.5rem] z-40 w-[min(400px,calc(100vw-1.5rem))] rounded-xl border border-red-500/70 bg-slate-950/95 p-4 shadow-2xl shadow-red-950/40 backdrop-blur lg:right-4">
      <div className="flex items-start justify-between gap-3">
        <div>
          <p className="flex items-center gap-2 text-[11px] font-semibold uppercase tracking-[0.14em] text-red-400">
            <span className="relative flex h-2.5 w-2.5"><span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-red-500 opacity-60 motion-reduce:animate-none" /><span className="relative inline-flex h-2.5 w-2.5 rounded-full bg-red-500" /></span>
            Issue detected · {issue.type}
          </p>
          <h2 className="mt-1 text-lg font-semibold leading-snug text-slate-50">{issue.title}</h2>
        </div>
        <button type="button" onClick={() => open(null)} className="rounded-md border border-slate-600 px-2.5 py-1 text-sm text-slate-200 hover:border-slate-400" aria-label="Close">×</button>
      </div>
      <p className="mt-2 text-sm leading-relaxed text-slate-300">{issue.detail}</p>
      <p className="mt-2 text-xs text-slate-400">Source: {issue.source} · <span className="font-mono">{issue.records[0]}</span></p>
      <H3>Lots exposed: {issue.lots.length}</H3>
      <Lots lots={issue.lots} />
      <H3>Customer complaints linked</H3>
      {issue.complaints.length ? (
        <ul className="mt-1 text-sm text-slate-200">{issue.complaints.map((c) => <li key={c.complaint_id}><span className="font-mono text-amber-300">{c.complaint_id}</span> · lot {c.batch_id}: {c.symptom}</li>)}</ul>
      ) : <p className="mt-1 text-sm text-slate-400">None yet. The exposed lots are the early warning.</p>}
      <div className="mt-4 flex flex-wrap gap-2">
        {complaint && (
          <button type="button" disabled={busy} onClick={() => investigate(complaint.complaint_id)} className={`${btn} bg-sky-400 text-slate-950`}>
            {busy ? "Investigating…" : `Investigate root cause (${complaint.complaint_id})`}
          </button>
        )}
        <button type="button" onClick={() => ask(issue.lots[0] ? `What was lot ${issue.lots[0].batch_id} made from?` : `Show ${issue.station} temperature breaches`)} className={`${btn} border border-slate-600 text-slate-100`}>Ask the assistant</button>
      </div>
    </div>
  );
}

function Result({ inv }: { inv: Investigation }) {
  const decide = useTwin((s) => s.decide);
  const select = useTwin((s) => s.select);
  const f = inv.findings, h = f.confirmed;
  const sections: [string, string][] = [["D2_problem", "D2 Problem"], ["D3_containment", "D3 Containment"], ["D4_root_cause", "D4 Root cause"], ["D5_D7_actions", "D5–D7 Actions"]];
  return (
    <section className="mt-4 border-t border-slate-800 pt-3">
      <p className="text-[11px] font-semibold uppercase tracking-[0.14em] text-sky-400">Investigation · complaint {inv.case.complaint_id}</p>
      <h2 className="mt-0.5 text-lg font-semibold leading-snug text-slate-50">{inv.case.symptom}</h2>
      <div className={`mt-3 border-l-2 px-3 py-2 text-sm ${h ? "border-red-500 bg-red-500/10 text-red-100" : "border-amber-500 bg-amber-500/10 text-amber-100"}`}>
        {h ? <>Cause found: {h.claim}.{h.station && <button type="button" onClick={() => select(h.station)} className="ml-2 underline">Show in 3D</button>}</>
           : "No cause confirmed. The records rule out every cause tested, so this goes to the engineer instead of a guess."}
      </div>
      <H3>Causes tested</H3>
      <ul className="mt-1 space-y-1 text-[13px]">
        {inv.hypotheses.map((x) => (
          <li key={x.id} className="flex items-start gap-2"><span className={`mt-0.5 shrink-0 rounded px-1.5 text-[11px] font-semibold ${STATUS[x.status]}`}>{x.status}</span><span className="text-slate-200">{x.claim}</span></li>
        ))}
      </ul>
      <H3>Evidence, each re-checked against its record</H3>
      <ul className="mt-1 space-y-1.5 text-[13px]">
        {inv.evidence.filter((e) => h ? h.supports.includes(e.claim_id) || e.claim_id === "c-case" : true).map((e) => (
          <li key={e.claim_id} className="text-slate-200">{e.ok ? <span className="text-emerald-400">✓</span> : <span className="text-red-400">✗</span>} {e.claim}
            <span className="block font-mono text-[11px] text-slate-400">{e.record_id} · {e.field} = {String(e.value)}</span></li>
        ))}
      </ul>
      {f.scope.length > 0 && (<><H3>Lots to act on · rule: {f.rule}</H3><Lots lots={f.scope} /></>)}
      <H3>8D draft</H3>
      <div className="mt-1 space-y-1.5 text-[13px] text-slate-200">
        {sections.map(([k, label]) => {
          const st = inv.draft[k] as { text: string; cites: string[] }[] | undefined;
          return st?.length ? <p key={k}><span className="block text-xs text-slate-400">{label}</span>{st.map((x) => x.text).join(" ")}</p> : null;
        })}
      </div>
      {inv.approval ? (
        <p className="mt-3 text-sm text-emerald-300">{inv.approval.decision === "approved" ? "Approved" : "Rejected"} by {inv.approval.by}. Logged <span className="font-mono text-xs">{inv.approval.log.slice(0, 12)}…</span></p>
      ) : (
        <div className="mt-3 flex gap-2">
          <button type="button" onClick={() => decide("approved")} className={`${btn} bg-emerald-400 text-slate-950`}>Approve 8D draft</button>
          <button type="button" onClick={() => decide("rejected")} className={`${btn} border border-slate-600 text-slate-100`}>Reject</button>
        </div>
      )}
      <p className="mt-2 text-xs text-slate-500">Nothing is written to SAP or sent to the customer.</p>
    </section>
  );
}

/** Left panel for the "Live feed" view. */
export function FeedPanel() {
  const plant = usePlant();
  const feed = useTwin((s) => s.feed);
  const through = useTwin((s) => s.feedThrough);
  const issues = useTwin((s) => s.issues);
  const inv = useTwin((s) => s.investigation);
  const busy = useTwin((s) => s.investigating);
  const open = useTwin((s) => s.openIssue);
  const select = useTwin((s) => s.select);
  const setPlant = useTwin((s) => s.setPlant);
  const investigate = useTwin((s) => s.investigate);
  const top = useRef<HTMLDivElement>(null);
  useEffect(() => { if (inv) top.current?.parentElement?.scrollTo({ top: 0 }); }, [inv]);
  if (plant.id !== "fasteners") {
    return (
      <>
        <p className="text-[11px] font-semibold uppercase tracking-[0.14em] text-sky-400">Live feed</p>
        <p className="mt-2 text-sm text-slate-300">The live feed runs on the fastener plant.</p>
        <button type="button" onClick={() => { setPlant("fasteners"); useTwin.getState().setMode("feed"); }} className={`${btn} mt-3 bg-sky-400 text-slate-950`}>Open the fastener plant</button>
      </>
    );
  }
  return (
    <div ref={top}>
      <p className="text-[11px] font-semibold uppercase tracking-[0.14em] text-sky-400">Live feed · Ignition + SAP</p>
      <h2 className="mt-0.5 text-lg font-semibold leading-snug text-slate-50">
        {feed === "ok" ? `${issues.length} issues detected` : feed === "offline" ? "Investigation service not connected" : "Reading the feed…"}
      </h2>
      <p className="mt-1.5 text-sm leading-relaxed text-slate-300">
        {feed === "offline"
          ? "Open the twin from the signed-in site to see live issues."
          : <>Machine values arrive from Ignition and quality records from SAP. A reading outside its limit or a goods-receipt deviation opens an issue on the station. Data through {when(through)} · simulated plant.</>}
      </p>
      <ol className="mt-3 space-y-2">
        {issues.map((i) => (
          <li key={i.id} className="rounded-lg border border-slate-700 bg-slate-900/70 p-2.5">
            <button type="button" onClick={() => { select(i.station); open(i.id); }} className="w-full text-left">
              <p className="flex items-center gap-2 text-sm font-semibold text-slate-100"><span className="h-2 w-2 shrink-0 rounded-full bg-red-500" />{i.title}</p>
              <p className="mt-0.5 text-xs text-slate-400">{i.type} · {i.station_name} · {i.lots.length} lots exposed{i.complaints.length ? ` · complaint ${i.complaints.map((c) => c.complaint_id).join(", ")}` : ""}</p>
            </button>
          </li>
        ))}
      </ol>
      {feed === "ok" && (
        <p className="mt-2 text-xs text-slate-500">Complaint 300004 (rattling noise) has no matching issue: try it in the assistant, which says so rather than guess.
          <button type="button" disabled={busy} onClick={() => investigate("300004")} className="ml-1 underline">Investigate it</button></p>
      )}
      {busy && <p className="mt-4 text-sm text-sky-300">Investigating: testing every competing cause against the records…</p>}
      {inv && <Result inv={inv} />}
    </div>
  );
}

const SUGGEST = ["Why did complaint 300001 fail?", "Where did lot B11 go?", "What was lot B25 made from?", "Show oven temperature breaches", "How do we connect this to our real systems?"];

/** Floating plant assistant, available in every view. */
export function ChatDock() {
  const open = useTwin((s) => s.chatOpen);
  const setOpen = useTwin((s) => s.setChatOpen);
  const chat = useTwin((s) => s.chat);
  const busy = useTwin((s) => s.chatBusy);
  const ask = useTwin((s) => s.ask);
  const [text, setText] = useState("");
  const end = useRef<HTMLDivElement>(null);
  useEffect(() => { end.current?.scrollIntoView({ block: "end" }); }, [chat, busy]);
  if (!open) {
    return (
      <button type="button" onClick={() => setOpen(true)} className="absolute bottom-[calc(44dvh+0.75rem)] right-3 z-40 rounded-full border border-sky-400/60 bg-slate-950/95 px-4 py-2.5 text-sm font-semibold text-sky-200 shadow-xl hover:border-sky-300 lg:bottom-4 lg:right-4">
        Ask the plant
      </button>
    );
  }
  return (
    <section aria-label="Plant assistant" className="absolute bottom-[calc(44dvh+0.75rem)] right-3 z-40 flex h-[min(480px,60dvh)] w-[min(400px,calc(100vw-1.5rem))] flex-col rounded-xl border border-slate-700 bg-slate-950/95 shadow-2xl backdrop-blur lg:bottom-4 lg:right-4">
      <header className="flex items-center justify-between border-b border-slate-800 px-3 py-2">
        <div><p className="text-sm font-semibold text-slate-100">Plant assistant</p><p className="text-[11px] text-slate-400">Answers only from this plant&apos;s records, with sources</p></div>
        <button type="button" onClick={() => setOpen(false)} className="rounded-md border border-slate-600 px-2.5 py-1 text-sm text-slate-200" aria-label="Close assistant">×</button>
      </header>
      <div className="twin-scroll min-h-0 flex-1 space-y-2 overflow-y-auto px-3 py-2 text-sm">
        {chat.length === 0 && (
          <div className="flex flex-wrap gap-1.5">{SUGGEST.map((q) => (
            <button key={q} type="button" onClick={() => ask(q)} className="rounded-full border border-slate-600 px-2.5 py-1 text-left text-xs text-slate-200 hover:border-sky-400">{q}</button>
          ))}</div>
        )}
        {chat.map((m, i) => (
          <p key={i} className={`whitespace-pre-line rounded-lg px-3 py-2 leading-relaxed ${m.who === "you" ? "ml-8 bg-sky-500/20 text-sky-50" : "mr-4 bg-slate-800/80 text-slate-100"}`}>{m.text}</p>
        ))}
        {busy && <p className="mr-4 rounded-lg bg-slate-800/80 px-3 py-2 text-slate-400">Checking the records…</p>}
        <div ref={end} />
      </div>
      <form onSubmit={(e) => { e.preventDefault(); ask(text); setText(""); }} className="flex gap-2 border-t border-slate-800 p-2">
        <input value={text} onChange={(e) => setText(e.target.value)} placeholder="Ask about a complaint, lot or machine" className="min-w-0 flex-1 rounded-md border border-slate-700 bg-slate-900 px-3 py-2 text-sm text-slate-100 placeholder:text-slate-500 focus:border-sky-400 focus:outline-none" />
        <button type="submit" disabled={busy || !text.trim()} className={`${btn} bg-sky-400 text-slate-950`}>Ask</button>
      </form>
    </section>
  );
}
