"use client";
// Engineering (PLM) tools for the open plant: change impact with a change-point test, BOM compare, BOM material
// wastage against the drawing's GD&T and the actual goods movements, drawing checks, cited engineering search,
// assembly instructions drafted from the BOM and validated, and a design-review release gate. Simulated PLM data.
import { useCallback, useEffect, useState } from "react";
import { createPortal } from "react-dom";

type J = Record<string, any>; // eslint-disable-line @typescript-eslint/no-explicit-any
const btn = "rounded-md px-3 py-1.5 text-sm font-semibold focus-visible:outline focus-visible:outline-2 focus-visible:outline-sky-400 disabled:opacity-50";
const sel = "mt-1 block rounded border border-slate-700 bg-slate-950 px-2 py-1.5 text-[13px] text-slate-100";
const ENG_PLANTS = ["car", "tractor", "backhoe"];
const TABS = [["eco", "Changes (ECO)"], ["bom", "BOM compare"], ["waste", "Material wastage"], ["dwg", "Drawings"], ["ask", "Ask engineering"], ["wi", "Assembly instructions"], ["review", "Design review"], ["files", "Your files"]] as const;
type Tab = (typeof TABS)[number][0];
const ASK: Record<string, string[]> = {
  tractor: ["What torque applies to the joint bolts at rev D?", "What must happen after a nutrunner restart?", "Was the new bolt coating PPAP approved?"],
  car: ["How often are electrode tips dressed?", "What nugget size is required on the rear floor?", "What torque for the wheel nuts?"],
  backhoe: ["What crimp diameter for the second-supplier hose?", "When is the crimp diameter measured?", "What torque for the wheel nuts?"],
};
const CHIP: Record<string, string> = {
  pass: "bg-emerald-500/15 text-emerald-200", updated: "bg-emerald-500/15 text-emerald-200", justified: "bg-emerald-500/15 text-emerald-200", ruled_out: "bg-emerald-500/15 text-emerald-200",
  warn: "bg-amber-500/15 text-amber-200", review: "bg-amber-500/15 text-amber-200", medium: "bg-amber-500/15 text-amber-200", understated: "bg-amber-500/15 text-amber-200", inconclusive: "bg-amber-500/15 text-amber-200",
  fail: "bg-red-500/15 text-red-200", "needs update": "bg-red-500/15 text-red-200", high: "bg-red-500/15 text-red-200", overstated: "bg-red-500/15 text-red-200", suspect: "bg-red-500/15 text-red-200",
  low: "bg-slate-700/60 text-slate-300", implemented: "bg-sky-500/15 text-sky-200", open: "bg-amber-500/15 text-amber-200",
};
const LABEL: Record<string, string> = { ruled_out: "Ruled out", suspect: "Likely cause", inconclusive: "Inconclusive", pass: "Pass", warn: "Warning", fail: "Blocking", justified: "Justified", overstated: "Overstated", understated: "Understated" };
const Chip = ({ s, children }: { s: string; children?: React.ReactNode }) => <span className={`whitespace-nowrap rounded-full px-2 py-0.5 text-[11px] font-semibold ${CHIP[s] ?? "bg-slate-700 text-slate-200"}`}>{children ?? LABEL[s] ?? s}</span>;
const inr = (n: number) => `₹${Math.round(n).toLocaleString("en-IN")}`;
const Err = ({ e }: { e: string | null }) => e ? <p className="mt-3 rounded border border-red-700/60 bg-red-500/10 px-3 py-2 text-sm text-red-200">{e}</p> : null;

async function get(url: string, init?: RequestInit) {
  const r = await fetch(url, { credentials: "same-origin", ...init, headers: init?.body && typeof init.body === "string" ? { "content-type": "application/json" } : undefined });
  const j = await r.json().catch(() => null);
  if (!r.ok) throw new Error(j?.detail ?? `Request failed (${r.status})`);
  return j;
}

export function EngineeringButton({ plant, kind }: { plant: string; kind: string }) {
  const [open, setOpen] = useState(false);
  if (!ENG_PLANTS.includes(kind)) return null;
  return (
    <>
      <button type="button" onClick={() => setOpen(true)} className="rounded px-2.5 py-1.5 text-[13px] font-semibold text-slate-200 bg-slate-800 hover:bg-slate-700 hover:text-white lg:px-2 lg:py-1 lg:text-xs focus-visible:outline focus-visible:outline-2 focus-visible:outline-sky-400">
        Engineering
      </button>
      {open && createPortal(<Panel plant={plant} onClose={() => setOpen(false)} />, document.body)}
    </>
  );
}

function Panel({ plant, onClose }: { plant: string; onClose: () => void }) {
  const [tab, setTab] = useState<Tab>("eco");
  const [sum, setSum] = useState<J | null>(null);
  const [err, setErr] = useState<string | null>(null);
  useEffect(() => { const k = (e: KeyboardEvent) => e.key === "Escape" && onClose(); addEventListener("keydown", k); return () => removeEventListener("keydown", k); }, [onClose]);
  const loadSum = useCallback(() => { get(`/api/plant/${plant}/eng/summary`).then(setSum).catch((e) => setErr(e.message)); }, [plant]);
  useEffect(() => { loadSum(); }, [loadSum]);
  return (
    <div className="fixed inset-0 z-[60] flex items-center justify-center bg-slate-950/70 p-3 backdrop-blur-sm" role="dialog" aria-modal="true" aria-label="Engineering">
      <div className="flex max-h-[92dvh] w-[min(1080px,100%)] flex-col overflow-hidden rounded-2xl border border-slate-700 bg-slate-950 text-slate-100 shadow-2xl">
        <header className="border-b border-slate-800 px-5 py-3">
          <div className="flex items-center justify-between gap-3">
            <div>
              <h2 className="text-lg font-semibold">Engineering</h2>
              <p className="text-[12px] text-slate-400">PLM data for the {sum?.product?.toLowerCase() ?? "plant"}: parts, BOMs, changes, drawings and specifications. {sum?.imported?.length ? `Demo data plus your files (${sum.imported.length} kinds).` : "Simulated; add your own on Your files."}</p>
            </div>
            <button type="button" onClick={onClose} aria-label="Close" className="rounded-md border border-slate-700 px-2.5 py-1 text-slate-300 hover:text-white">×</button>
          </div>
          <div className="twin-scroll mt-2 flex gap-1 overflow-x-auto" role="tablist">
            {TABS.map(([id, l]) => (
              <button key={id} type="button" role="tab" aria-selected={tab === id} onClick={() => setTab(id)}
                className={`whitespace-nowrap rounded-md px-3 py-1 text-[13px] font-semibold ${tab === id ? "bg-slate-700 text-white" : "text-slate-400 hover:bg-slate-900 hover:text-slate-200"}`}>{l}</button>
            ))}
          </div>
        </header>
        <div className="twin-scroll min-h-0 flex-1 overflow-y-auto px-5 py-4">
          <Err e={err} />
          {sum && (
            tab === "eco" ? <EcoTab plant={plant} sum={sum} /> : tab === "bom" ? <BomTab plant={plant} sum={sum} /> : tab === "waste" ? <WasteTab plant={plant} /> :
            tab === "dwg" ? <DwgTab plant={plant} /> : tab === "ask" ? <AskTab plant={plant} kind={sum.kind ?? plant} ai={sum.ai} /> : tab === "wi" ? <WiTab plant={plant} sum={sum} /> : tab === "files" ? <ImportTab plant={plant} onChange={loadSum} /> : <ReviewTab plant={plant} sum={sum} />
          )}
        </div>
      </div>
    </div>
  );
}

function Approvals({ plant, item, initial }: { plant: string; item: string; initial: Record<string, string> }) {
  const [ap, setAp] = useState(initial);
  const [role, setRole] = useState<string | null>(null);
  const [name, setName] = useState("");
  const [reason, setReason] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const sign = async () => {
    setBusy(true); setErr(null);
    try { const j = await get(`/api/plant/${plant}/eng/approve`, { method: "POST", body: JSON.stringify({ item, role, decision: "Approved", reason, signed_name: name }) }); setAp(j.approvals); setRole(null); setReason(""); }
    catch (e) { setErr((e as Error).message); }
    setBusy(false);
  };
  return (
    <div className="mt-3 rounded-lg border border-slate-800 bg-slate-900/60 px-3 py-2 text-[12.5px]">
      <div className="flex flex-wrap items-center gap-2">
        <span className="font-semibold text-slate-300">Sign-offs</span>
        {Object.entries(ap).map(([r, v]) => (
          <span key={r} className="flex items-center gap-1.5">
            <span className="text-slate-400">{r}:</span>
            {String(v).startsWith("Approved") ? <Chip s="pass">{v}</Chip> : (
              <button type="button" onClick={() => { setRole(r); setErr(null); }} className="rounded border border-slate-600 px-2 py-0.5 text-[11.5px] font-semibold text-slate-200 hover:border-sky-400">Pending · sign as {r}</button>
            )}
          </span>
        ))}
      </div>
      {role && (
        <div className="mt-2 flex flex-wrap items-end gap-2 border-t border-slate-800 pt-2">
          <label className="text-[11.5px] text-slate-400">Your full name<input value={name} onChange={(e) => setName(e.target.value)} className="mt-0.5 block w-44 rounded border border-slate-700 bg-slate-950 px-2 py-1 text-[12.5px]" /></label>
          <label className="min-w-[220px] flex-1 text-[11.5px] text-slate-400">Reason for signing as {role}<input value={reason} onChange={(e) => setReason(e.target.value)} placeholder="e.g. Reviewed the drawings and the PFMEA" className="mt-0.5 block w-full rounded border border-slate-700 bg-slate-950 px-2 py-1 text-[12.5px]" /></label>
          <button type="button" disabled={busy} onClick={sign} className="rounded bg-sky-500 px-3 py-1 text-[12.5px] font-semibold text-slate-950">{busy ? "Signing…" : "Sign"}</button>
          <button type="button" onClick={() => setRole(null)} className="rounded border border-slate-700 px-2 py-1 text-[12px] text-slate-300">Cancel</button>
          <p className="basis-full text-[11px] text-slate-500">Your signature records your sign-in address, the name you type, the reason and the time, chained to the workspace&apos;s previous sign-off. Needs the {role.toLowerCase()} role.</p>
          {err && <p className="basis-full text-[12px] text-red-300">{err}</p>}
        </div>
      )}
    </div>
  );
}

function EcoTab({ plant, sum }: { plant: string; sum: J }) {
  const [id, setId] = useState<string>(sum.ecos[0]?.id);
  const [d, setD] = useState<J | null>(null);
  const [err, setErr] = useState<string | null>(null);
  useEffect(() => { get(`/api/plant/${plant}/eng/eco/${id}`).then(setD).catch((e) => setErr(e.message)); }, [plant, id]);
  const cp = d?.change_point;
  return (
    <div>
      <div className="grid gap-2 sm:grid-cols-2">
        {sum.ecos.map((e: J) => (
          <button key={e.id} type="button" aria-pressed={id === e.id} onClick={() => setId(e.id)}
            className={`rounded-xl border p-3 text-left ${id === e.id ? "border-sky-400 bg-sky-500/10" : "border-slate-700 bg-slate-900 hover:border-slate-500"}`}>
            <p className="flex items-center gap-2 text-[14px] font-semibold">{e.id} <Chip s={e.status}>{e.status === "open" ? "Open" : "In production"}</Chip></p>
            <p className="mt-1 text-[12.5px] leading-snug text-slate-300">{e.title}</p>
            <p className="mt-0.5 text-[12px] text-slate-500">{e.station_name}</p>
          </button>
        ))}
      </div>
      <Err e={err} />
      {(!d || d.eco.id !== id) && !err && <p className="mt-3 text-sm text-slate-400">Tracing the change…</p>}
      {d && d.eco.id === id && (
        <>
          <p className="mt-3 text-[13.5px] text-slate-200">{d.eco.reason} <span className="text-amber-200">Risk: {d.eco.risk}</span></p>
          <p className="mt-1 text-[13px] font-semibold text-slate-100">{d.report}</p>
          {cp?.tested && (
            <div className="mt-3 rounded-xl border border-slate-700 bg-slate-900/70 p-3">
              <p className="flex items-center gap-2 text-[13px] font-semibold text-slate-100">Change-point test against this plant&apos;s batches <Chip s={cp.verdict} /></p>
              <div className="mt-2 grid grid-cols-2 gap-2 text-center sm:grid-cols-4">
                {[["Took effect", cp.effective.slice(5, 16).replace("T", " ")], ["Batches before", `${cp.before} · ${cp.before_failed} failed`], ["Batches after", `${cp.after} · ${cp.after_failed} failed`], ["Failure window", cp.window ? `${cp.window[0].slice(5, 16).replace("T", " ")}–${cp.window[1].slice(11, 16)}` : "none"]].map(([k, v]) => (
                  <div key={k} className="rounded-lg bg-slate-950 px-2 py-1.5"><p className="text-[11px] text-slate-500">{k}</p><p className="text-[13px] font-semibold tabular-nums text-slate-100">{v}</p></div>
                ))}
              </div>
              <p className="mt-2 text-[13px] text-slate-200">{cp.text}</p>
              {cp.ppap && <p className="mt-1 text-[12px] text-slate-400">Supporting record {cp.ppap.id}: {cp.ppap.text}</p>}
            </div>
          )}
          <div className="mt-3 grid gap-3 md:grid-cols-[1fr_1.4fr]">
            <div>
              <h3 className="text-[13px] font-semibold text-slate-300">What changes</h3>
              <ul className="mt-1 space-y-1.5">{d.changes.map((c: J) => (
                <li key={c.part} className="rounded-lg border border-slate-800 bg-slate-900/60 px-3 py-2 text-[12.5px]">
                  <p className="font-semibold text-slate-100">{c.part} · {c.name} {c.sc && <Chip s="medium">{c.sc}</Chip>}</p>
                  <p className="text-slate-400">{c.from} → {c.to}</p>
                  <p className="text-slate-400">Cost per unit {c.cost_delta >= 0 ? "+" : "−"}{inr(Math.abs(c.cost_delta))}</p>
                </li>))}
              </ul>
              <h3 className="mt-3 text-[13px] font-semibold text-slate-300">Where used</h3>
              <p className="mt-1 text-[12.5px] text-slate-300">{d.variants.join(" · ")}</p>
            </div>
            <div>
              <h3 className="text-[13px] font-semibold text-slate-300">Documents and checks it touches</h3>
              <div className="twin-scroll mt-1 overflow-x-auto rounded-lg border border-slate-800">
                <table className="w-full min-w-[460px] text-left text-[12.5px]">
                  <tbody>{d.items.map((i: J) => (
                    <tr key={i.kind + i.id} className="border-t border-slate-800 align-top first:border-0">
                      <td className="px-2.5 py-1.5"><p className="font-semibold text-slate-100">{i.id}</p><p className="text-[11.5px] text-slate-500">{i.kind}</p></td>
                      <td className="px-2.5 py-1.5 text-slate-300">{i.title}<p className="text-[11.5px] text-slate-500">{i.why}</p></td>
                      <td className="px-2.5 py-1.5"><Chip s={i.status}>{i.status === "needs update" ? "Needs update" : i.status === "review" ? "Review" : "Updated"}</Chip></td>
                    </tr>))}
                  </tbody>
                </table>
              </div>
            </div>
          </div>
          <Approvals key={d.eco.id} plant={plant} item={d.eco.id} initial={d.approvals} />
        </>
      )}
    </div>
  );
}

function variantOpts(sum: J) {
  return sum.variants.flatMap((v: J) => v.revs.map((r: string) => ({ id: `${v.id}:${r}`, label: `${v.id} rev ${r}${r === v.release ? " (released)" : ""} · ${v.name}` })));
}

function BomTab({ plant, sum }: { plant: string; sum: J }) {
  const opts = variantOpts(sum);
  const [a, setA] = useState(opts[0]?.id);
  const [b, setB] = useState(opts[opts.length - 1]?.id);
  const [d, setD] = useState<J | null>(null);
  const [err, setErr] = useState<string | null>(null);
  useEffect(() => { get(`/api/plant/${plant}/eng/bom/diff?a=${encodeURIComponent(a)}&b=${encodeURIComponent(b)}`).then(setD).catch((e) => setErr(e.message)); }, [plant, a, b]);
  const Row = ({ x, tone }: { x: J; tone: string }) => <li className={`rounded border-l-2 ${tone} bg-slate-900/60 px-2.5 py-1 text-[12.5px] text-slate-200`}>{x.pn} rev {x.rev} · {x.name} · {x.qty} × {inr(x.cost)} · {x.supplier}</li>;
  return (
    <div>
      <p className="text-[12.5px] text-slate-400">Is / is-not: compare the BOM of a failing build with a good one, or two revisions of a variant. Differences point at parts and suppliers to check.</p>
      <div className="mt-2 flex flex-wrap gap-3">
        <label className="text-[12px] text-slate-400">Compare<select value={a} onChange={(e) => setA(e.target.value)} className={sel}>{opts.map((o: J) => <option key={o.id} value={o.id}>{o.label}</option>)}</select></label>
        <label className="text-[12px] text-slate-400">with<select value={b} onChange={(e) => setB(e.target.value)} className={sel}>{opts.map((o: J) => <option key={o.id} value={o.id}>{o.label}</option>)}</select></label>
      </div>
      <Err e={err} />
      {d && (
        <>
          <p className="mt-3 text-[13.5px] font-semibold text-slate-100">{d.summary} <span className="font-normal text-slate-400">({inr(d.cost_a)} → {inr(d.cost_b)} per unit)</span></p>
          <div className="mt-2 grid gap-3 md:grid-cols-3">
            <div><h3 className="text-[13px] font-semibold text-emerald-300">Added</h3><ul className="mt-1 space-y-1">{d.added.length ? d.added.map((x: J) => <Row key={x.pn} x={x} tone="border-emerald-400" />) : <li className="text-[12.5px] text-slate-500">None</li>}</ul></div>
            <div><h3 className="text-[13px] font-semibold text-red-300">Removed</h3><ul className="mt-1 space-y-1">{d.removed.length ? d.removed.map((x: J) => <Row key={x.pn} x={x} tone="border-red-400" />) : <li className="text-[12.5px] text-slate-500">None</li>}</ul></div>
            <div><h3 className="text-[13px] font-semibold text-amber-300">Changed</h3><ul className="mt-1 space-y-1">{d.changed.length ? d.changed.map((c: J) => (
              <li key={c.pn} className="rounded border-l-2 border-amber-400 bg-slate-900/60 px-2.5 py-1 text-[12.5px] text-slate-200">{c.pn} · {c.name}<p className="text-slate-400">rev {c.from.rev} → {c.to.rev}; {c.what.join(", ")}; {c.from.supplier} → {c.to.supplier}</p></li>
            )) : <li className="text-[12.5px] text-slate-500">None</li>}</ul></div>
          </div>
          {d.risks.length > 0 && (<><h3 className="mt-3 text-[13px] font-semibold text-slate-300">Release risks</h3>
            <ul className="mt-1 space-y-1">{d.risks.map((r: J, i: number) => <li key={i} className="flex gap-2 text-[12.5px] text-slate-200"><Chip s={r.level}>{r.level}</Chip>{r.text}</li>)}</ul></>)}
        </>
      )}
    </div>
  );
}

function WasteTab({ plant }: { plant: string }) {
  const [d, setD] = useState<J | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const load = useCallback(() => { get(`/api/plant/${plant}/eng/wastage`).then(setD).catch((e) => setErr(e.message)); }, [plant]);
  useEffect(() => { load(); }, [load]);
  return (
    <div>
      <p className="text-[13px] text-slate-300">Is the wastage in the BOM real? For each bought casting, forging or sheet, the drawing&apos;s tolerances and GD&amp;T say how much material must come off.
        That is compared with the BOM&apos;s gross weight and with what the plant actually receives or issues per batch.</p>
      <Err e={err} />
      {d && (
        <>
          <p className="mt-2 text-[13.5px] font-semibold text-slate-100">Money at stake: {inr(d.total_impact_inr)} a year across {d.items.length} parts.</p>
          <div className="mt-3 space-y-3">{d.items.map((i: J) => <WasteCard key={i.pn} i={i} />)}</div>
          <CustomCheck plant={plant} allowances={d.allowances} />
          <AllowanceEditor plant={plant} allowances={d.allowances} onSaved={load} />
          <p className="mt-3 text-[12px] text-slate-500">{d.note}</p>
        </>
      )}
    </div>
  );
}

function WasteCard({ i }: { i: J }) {
  const vals = [i.bom_gross_kg, i.justified_gross_kg, i.actual?.mean].filter((x) => typeof x === "number");
  const max = Math.max(...vals, 1) * 1.04;
  const bars: [string, number | null, string, string][] = [
    ["BOM says", i.bom_gross_kg, i.bom_waste_pct != null ? `${i.bom_waste_pct}% wastage` : "", "bg-slate-400"],
    ["Drawing justifies", i.justified_gross_kg, i.justified_waste_pct != null ? `${i.justified_waste_pct}%` : "", "bg-sky-400"],
    [i.actual ? `Actual, ${i.actual.batches || "typed"}${i.actual.batches ? " batches" : ""}` : "Actual", i.actual?.mean ?? null, i.actual_waste_pct != null ? `${i.actual_waste_pct}%` : "", "bg-emerald-400"],
  ];
  return (
    <article className="rounded-xl border border-slate-800 bg-slate-900/60 p-3">
      <div className="flex flex-wrap items-center gap-2">
        <h3 className="text-[14px] font-semibold">{i.pn} · {String(i.label).charAt(0).toUpperCase() + String(i.label).slice(1)}</h3><Chip s={i.verdict}>{LABEL[i.verdict] ?? "Incomplete"}</Chip>
        <span className="text-[12px] text-slate-500">{[i.form, i.material, i.drawing && `drawing ${i.drawing}`, i.net_kg && `finished ${i.net_kg} kg`, i.source !== "demo" && `from ${i.source}`].filter(Boolean).join(" · ")}</span>
      </div>
      <div className="mt-2 space-y-1.5">
        {bars.map(([k, v, note, c]) => (
          <div key={k} className="grid grid-cols-[120px_1fr_170px] items-center gap-2 text-[12.5px]">
            <span className="text-slate-400">{k}</span>
            <div className="h-3 rounded bg-slate-800">{v != null && <div className={`h-3 rounded ${c}`} style={{ width: `${(100 * v) / max}%` }} />}</div>
            <span className="tabular-nums text-slate-200">{v != null ? <>{v} kg <span className="text-slate-500">· {note}</span></> : <span className="text-slate-500">not given</span>}</span>
          </div>
        ))}
      </div>
      <p className="mt-2 text-[13px] text-slate-100">{i.text}</p>
      {i.impact_inr > 0 && <p className="mt-0.5 text-[12.5px] text-amber-200">Impact: {inr(i.impact_inr)} a year at {Number(i.volume).toLocaleString("en-IN")} units and ₹{i.price_kg}/kg.{i.billed && ` ${i.billed}.`}</p>}
      {i.missing?.length > 0 && i.verdict !== "incomplete" && <p className="mt-0.5 text-[12px] text-slate-400">Not counted: {i.missing.join("; ")}.</p>}
      {(i.lines.length > 0 || i.actual) && (
        <details className="mt-2">
          <summary className="cursor-pointer text-[12.5px] font-semibold text-sky-300">Evidence: what the drawing calls for</summary>
          {i.lines.length > 0 && (
            <div className="twin-scroll mt-1 overflow-x-auto rounded-lg border border-slate-800">
              <table className="w-full min-w-[620px] text-left text-[12px]">
                <thead className="bg-slate-900 text-slate-400"><tr><th className="px-2.5 py-1.5 font-medium">Feature</th><th className="px-2.5 py-1.5 font-medium">GD&amp;T / tolerance</th><th className="px-2.5 py-1.5 font-medium">Allowance it needs</th><th className="px-2.5 py-1.5 text-right font-medium">kg</th></tr></thead>
                <tbody>{i.lines.map((l: J) => (
                  <tr key={l.feature} className="border-t border-slate-800 align-top"><td className="px-2.5 py-1.5 text-slate-200">{l.feature}</td><td className="px-2.5 py-1.5 text-slate-200">{l.gdt}</td>
                    <td className="px-2.5 py-1.5 text-slate-400">{l.rule}{l.plant_rule && <span className="ml-1 text-sky-300">(plant standard)</span>}</td><td className="px-2.5 py-1.5 text-right tabular-nums text-slate-200">{l.kg}</td></tr>
                ))}</tbody>
              </table>
            </div>
          )}
          {i.actual && <p className="mt-1 text-[12px] text-slate-400">Actual: {i.actual.source}; mean {i.actual.mean} kg{i.actual.batches ? `, range ${i.actual.min}–${i.actual.max} kg over ${i.actual.batches} batches` : ""}.{i.actual.rows?.length > 0 && ` Last: ${i.actual.rows.map((r: J) => `${r.lot} ${r.kg}`).join(", ")}.`}</p>}
        </details>
      )}
    </article>
  );
}

const num = (v: string) => (v.trim() === "" || isNaN(Number(v)) ? null : Number(v));

function CustomCheck({ plant, allowances }: { plant: string; allowances: J }) {
  const [ups, setUps] = useState<J[]>([]);
  const [f, setF] = useState<J>({ pn: "", drawing: "", material: "", form: "Casting", density: "7.85", net_kg: "", bom_gross_kg: "", price_kg: "", volume: "", actual_mean: "", features: [], missing: [], weights: 0 });
  const [res, setRes] = useState<J | null>(null);
  const [msg, setMsg] = useState<string | null>(null);
  useEffect(() => { get(`/api/plant/${plant}/eng/drawings`).then((j) => setUps(j.drawings.filter((x: J) => x.source === "upload" && x.dims?.length))).catch(() => undefined); }, [plant]);
  const s = (k: string) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) => setF({ ...f, [k]: e.target.value });
  const pick = async (id: string) => {
    setRes(null); setMsg(null);
    if (!id) return;
    try {
      const p = await get(`/api/plant/${plant}/eng/wastage/proposal/${id}`);
      setF({ ...p, density: String(p.density ?? 7.85), net_kg: p.net_kg ?? "", bom_gross_kg: p.bom_gross_kg ?? "", price_kg: "", volume: "", actual_mean: "", features: p.features.map((x: J) => ({ ...x, qty: "" })) });
    } catch (e) { setMsg((e as Error).message); }
  };
  const stl = async (file: File) => {
    const fd = new FormData(); fd.append("file", file); fd.append("density", String(f.density || 7.85));
    const r = await fetch(`/api/plant/${plant}/eng/cad`, { method: "POST", body: fd, credentials: "same-origin" });
    const j = await r.json().catch(() => null);
    if (!r.ok) { setMsg(j?.detail ?? "Could not read the file."); return; }
    setF({ ...f, net_kg: String(j.mass_kg) }); setMsg(`From the STL: ${j.volume_cm3} cm³, ${j.mass_kg} kg at ${j.density} g/cm³; box ${j.box_mm.join(" × ")} mm. ${j.note}`);
  };
  const setFeat = (k: number, key: string, v: string) => setF({ ...f, features: f.features.map((x: J, i: number) => (i === k ? { ...x, [key]: v } : x)) });
  const check = async () => {
    setMsg(null);
    const body = { pn: f.pn || "PART", drawing: f.drawing, material: f.material, form: f.form, density: num(String(f.density)) ?? 7.85, net_kg: num(String(f.net_kg)), bom_gross_kg: num(String(f.bom_gross_kg)),
      price_kg: num(String(f.price_kg)), volume: num(String(f.volume)), actual_mean: num(String(f.actual_mean)),
      features: f.features.filter((x: J) => x.feature).map((x: J) => ({ feature: x.feature, gdt: x.gdt ?? "", rule: x.rule, qty: num(String(x.qty ?? "")) })) };
    try { setRes(await get(`/api/plant/${plant}/eng/wastage/check`, { method: "POST", body: JSON.stringify(body) })); } catch (e) { setMsg((e as Error).message); }
  };
  const inp = "mt-1 block w-28 rounded border border-slate-700 bg-slate-950 px-2 py-1 text-[13px] text-slate-100";
  return (
    <section className="mt-5 rounded-xl border border-sky-800/60 bg-sky-500/5 p-3">
      <h3 className="text-[14px] font-semibold">Check a part from your own drawing</h3>
      <p className="mt-1 text-[12.5px] text-slate-400">Upload the drawing on the Drawings tab first: the GD&amp;T features that need machining stock are proposed here. Add each face&apos;s area (cm²) or a hole&apos;s volume (cm³) from your CAD measure tool,
        and the finished mass from the drawing, CAD or an STL export. Import your BOM and goods-receipt weights on the Your files tab to fill the rest.</p>
      <div className="mt-2 flex flex-wrap items-end gap-3">
        <label className="text-[12px] text-slate-400">Uploaded drawing<select onChange={(e) => pick(e.target.value)} className={sel} defaultValue="">
          <option value="">{ups.length ? "Choose…" : "None uploaded yet"}</option>{ups.map((u) => <option key={u.upload_id} value={u.upload_id}>{u.no} rev {u.rev} · {u.title}</option>)}
        </select></label>
        <button type="button" onClick={() => { setRes(null); setF({ ...f, features: [...f.features, { feature: "", gdt: "", rule: "ra_cast_face", qty: "" }] }); }} className={`${btn} border border-slate-700 text-slate-200`}>Add a feature by hand</button>
      </div>
      <div className="mt-3 flex flex-wrap gap-3">
        <label className="text-[12px] text-slate-400">Part no<input value={f.pn} onChange={s("pn")} className={inp} /></label>
        <label className="text-[12px] text-slate-400">Material<input value={f.material} onChange={s("material")} className={`${inp} w-40`} /></label>
        <label className="text-[12px] text-slate-400">Form<select value={f.form} onChange={s("form")} className={sel}><option>Casting</option><option>Forging</option><option>Bar</option></select></label>
        <label className="text-[12px] text-slate-400">Density g/cm³<input value={f.density} onChange={s("density")} inputMode="decimal" className={inp} /></label>
        <label className="text-[12px] text-slate-400">Finished mass kg<input value={f.net_kg} onChange={s("net_kg")} inputMode="decimal" className={inp} /></label>
        <label className={`${btn} cursor-pointer self-end border border-slate-700 text-[12.5px] text-slate-200`}>Mass from STL
          <input type="file" accept=".stl,.step,.stp" className="hidden" onChange={(e) => { const x = e.target.files?.[0]; if (x) stl(x); e.target.value = ""; }} /></label>
        <label className="text-[12px] text-slate-400">BOM gross kg<input value={f.bom_gross_kg} onChange={s("bom_gross_kg")} inputMode="decimal" className={inp} /></label>
        <label className="text-[12px] text-slate-400">Actual kg {f.weights ? `(${f.weights} weights imported)` : "(optional)"}<input value={f.actual_mean} onChange={s("actual_mean")} placeholder={f.weights ? "from your file" : ""} inputMode="decimal" className={inp} /></label>
        <label className="text-[12px] text-slate-400">Price ₹/kg<input value={f.price_kg} onChange={s("price_kg")} inputMode="decimal" className={inp} /></label>
        <label className="text-[12px] text-slate-400">Units a year<input value={f.volume} onChange={s("volume")} inputMode="numeric" className={inp} /></label>
      </div>
      {f.features.length > 0 && (
        <div className="twin-scroll mt-3 overflow-x-auto rounded-lg border border-slate-800">
          <table className="w-full min-w-[640px] text-left text-[12px]">
            <thead className="bg-slate-900 text-slate-400"><tr><th className="px-2.5 py-1.5 font-medium">Feature</th><th className="px-2.5 py-1.5 font-medium">GD&amp;T</th><th className="px-2.5 py-1.5 font-medium">Allowance rule</th><th className="px-2.5 py-1.5 font-medium">Area cm² / volume cm³</th></tr></thead>
            <tbody>{f.features.map((x: J, k: number) => (
              <tr key={k} className="border-t border-slate-800">
                <td className="px-2.5 py-1"><input aria-label="Feature" value={x.feature} onChange={(e) => setFeat(k, "feature", e.target.value)} className="w-48 rounded border border-slate-700 bg-slate-950 px-1.5 py-0.5" /></td>
                <td className="px-2.5 py-1"><input aria-label="GD&T" value={x.gdt} onChange={(e) => setFeat(k, "gdt", e.target.value)} className="w-28 rounded border border-slate-700 bg-slate-950 px-1.5 py-0.5" /></td>
                <td className="px-2.5 py-1"><select aria-label="Allowance rule" value={x.rule} onChange={(e) => setFeat(k, "rule", e.target.value)} className="rounded border border-slate-700 bg-slate-950 px-1.5 py-0.5">
                  {Object.entries(allowances).map(([r, a]: [string, J]) => <option key={r} value={r}>{a.text.split(":")[0]}{a.stock_mm != null ? ` (${a.stock_mm} mm)` : ""}</option>)}</select></td>
                <td className="px-2.5 py-1"><input aria-label="Area or volume" value={x.qty} onChange={(e) => setFeat(k, "qty", e.target.value)} inputMode="decimal" placeholder={allowances[x.rule]?.stock_mm == null ? "cm³" : "cm²"} className="w-24 rounded border border-slate-700 bg-slate-950 px-1.5 py-0.5" /></td>
              </tr>))}
            </tbody>
          </table>
        </div>
      )}
      <button type="button" onClick={check} className={`${btn} mt-3 bg-sky-500 text-slate-950`}>Check the wastage</button>
      {msg && <p className="mt-2 text-[12.5px] text-slate-300">{msg}</p>}
      {res && <div className="mt-3"><WasteCard i={res} /></div>}
    </section>
  );
}

function AllowanceEditor({ plant, allowances, onSaved }: { plant: string; allowances: J; onSaved: () => void }) {
  const [edit, setEdit] = useState<Record<string, string>>({});
  const save = async (rule: string, a: J) => {
    const v = edit[rule];
    if (v === undefined) return;
    await get(`/api/plant/${plant}/eng/allowances`, { method: "POST", body: JSON.stringify({ rule, text: a.text, stock_mm: num(v) }) }).catch(() => undefined);
    onSaved();
  };
  return (
    <details className="mt-4">
      <summary className="cursor-pointer text-[13px] font-semibold text-slate-200">Machining allowance standard ({Object.values(allowances).some((a: J) => a.plant) ? "this plant's values" : "typical values: set your own"})</summary>
      <div className="twin-scroll mt-2 overflow-x-auto rounded-lg border border-slate-800">
        <table className="w-full min-w-[560px] text-left text-[12px]">
          <tbody>{Object.entries(allowances).map(([r, a]: [string, J]) => (
            <tr key={r} className="border-t border-slate-800 first:border-0">
              <td className="px-2.5 py-1.5 text-slate-200">{a.text}{a.plant && <span className="ml-1 text-sky-300">(plant)</span>}</td>
              <td className="px-2.5 py-1.5">{a.stock_mm == null ? <span className="text-slate-500">whole volume</span> : (
                <span className="flex items-center gap-1.5"><input aria-label={`Stock for ${a.text}`} defaultValue={a.stock_mm} onChange={(e) => setEdit({ ...edit, [r]: e.target.value })} inputMode="decimal" className="w-16 rounded border border-slate-700 bg-slate-950 px-1.5 py-0.5" /> mm
                  <button type="button" onClick={() => save(r, a)} className="rounded border border-slate-600 px-2 py-0.5 text-[11.5px] text-slate-200 hover:border-sky-400">Save</button></span>)}</td>
            </tr>))}
          </tbody>
        </table>
      </div>
    </details>
  );
}

const IMPORTS = [
  { kind: "bom", label: "BOM", hint: "All revisions of each variant. Columns: variant, bom rev, part no, part rev, qty; optional description, station, supplier, unit cost, sc, drawing, spec, gross kg, net kg", accept: ".csv,.xlsx,.tsv,.txt" },
  { kind: "eco", label: "ECO / ECN list", hint: "Columns: eco, old part, new part (as PART/REV); optional title, status, effective date, station, reason, risk, documents updated", accept: ".csv,.xlsx,.tsv,.txt" },
  { kind: "control", label: "Control plan", hint: "Columns: part no, characteristic; optional station, lower, upper, unit, method, frequency, class, tag", accept: ".csv,.xlsx,.tsv,.txt" },
  { kind: "weights", label: "Goods-receipt weights", hint: "Columns: part no, kg; optional batch, date, source. One row per weighed casting, forging or coil", accept: ".csv,.xlsx,.tsv,.txt" },
  { kind: "spec", label: "Specifications and SOPs", hint: "Text PDF, Word or text. Answers in Ask engineering cite them", accept: ".pdf,.docx,.txt,.md" },
] as const;

function ImportTab({ plant, onChange }: { plant: string; onChange: () => void }) {
  const [list, setList] = useState<J[]>([]);
  const [busy, setBusy] = useState<string | null>(null);
  const [note, setNote] = useState<J | null>(null);
  const load = useCallback(() => { get(`/api/plant/${plant}/eng/imports`).then((j) => setList(j.imports)).catch(() => undefined); }, [plant]);
  useEffect(() => { load(); }, [load]);
  const send = async (kind: string, file: File) => {
    setBusy(kind); setNote(null);
    const fd = new FormData(); fd.append("kind", kind); fd.append("file", file);
    try {
      const r = await fetch(`/api/plant/${plant}/eng/import`, { method: "POST", body: fd, credentials: "same-origin" });
      const j = await r.json().catch(() => null);
      setNote(r.ok ? { kind, ...j } : { kind, ok: false, issues: [j?.detail ?? `Failed (${r.status})`] });
    } catch { setNote({ kind, ok: false, issues: ["Upload failed."] }); }
    setBusy(null); load(); onChange();
  };
  const sample = async (kind: string) => {
    const r = await fetch(`/api/plant/${plant}/eng/template/${kind}`, { credentials: "same-origin" });
    await send(kind, new File([await r.blob()], `${kind}-sample.${kind === "spec" ? "txt" : "csv"}`));
  };
  const del = async (id: string) => { await get(`/api/plant/${plant}/eng/imports/${id}`, { method: "DELETE" }).catch(() => undefined); load(); onChange(); };
  return (
    <div>
      <p className="text-[13px] text-slate-300">Bring the plant&apos;s own engineering data: exports from SAP (CS11, MSEG), Teamcenter or Windchill, or the quality folder. Each file is checked column by column and kept with its fingerprint.
        Every tab then works on these files together with the demo data; your rows win where a part, variant or ECO has the same id. Drawings go on the Drawings tab.</p>
      <div className="mt-3 grid gap-2 md:grid-cols-2">
        {IMPORTS.map((k) => (
          <div key={k.kind} className="rounded-xl border border-slate-800 bg-slate-900/60 p-3">
            <p className="text-[14px] font-semibold">{k.label}</p>
            <p className="mt-1 text-[12px] leading-snug text-slate-400">{k.hint}</p>
            <div className="mt-2 flex flex-wrap gap-2">
              <label className={`${btn} cursor-pointer bg-sky-500 text-[12.5px] text-slate-950`}>{busy === k.kind ? "Reading…" : "Upload"}
                <input type="file" accept={k.accept} className="hidden" disabled={!!busy} onChange={(e) => { const x = e.target.files?.[0]; if (x) send(k.kind, x); e.target.value = ""; }} /></label>
              <a href={`/api/plant/${plant}/eng/template/${k.kind}`} className={`${btn} border border-slate-700 text-[12.5px] text-slate-200`}>Template</a>
              <button type="button" disabled={!!busy} onClick={() => sample(k.kind)} className={`${btn} border border-slate-700 text-[12.5px] text-slate-200`}>Load the sample</button>
            </div>
            {note?.kind === k.kind && (
              <div className={`mt-2 rounded border px-2.5 py-1.5 text-[12px] ${note.ok ? "border-emerald-700/60 bg-emerald-500/10 text-emerald-100" : "border-red-700/60 bg-red-500/10 text-red-100"}`}>
                {note.ok ? note.message : "Not imported."}{note.issues?.length > 0 && <ul className="mt-1 list-disc pl-4">{note.issues.map((x: string, i: number) => <li key={i}>{x}</li>)}</ul>}
              </div>
            )}
          </div>
        ))}
      </div>
      <h3 className="mt-4 text-[13px] font-semibold text-slate-300">Imported for this plant</h3>
      {list.length === 0 ? <p className="mt-1 text-[12.5px] text-slate-500">Nothing yet. Load a sample to see how a file is read.</p> : (
        <ul className="mt-2 space-y-1.5">{list.map((x) => (
          <li key={x.id} className="rounded-lg border border-slate-800 bg-slate-900/60 px-3 py-2 text-[12.5px]">
            <div className="flex flex-wrap items-center gap-2"><Chip s="implemented">{x.label}</Chip><span className="font-semibold text-slate-100">{x.filename}</span>
              <span className="text-slate-500">{x.rows} {x.rows === 1 ? "row" : "rows"} · {x.uploaded_by} · {x.uploaded_at}</span>
              <button type="button" onClick={() => del(x.id)} className="ml-auto rounded border border-slate-700 px-2 py-0.5 text-[11.5px] text-slate-300 hover:border-red-400">Remove</button></div>
            {x.issues?.length > 0 && <p className="mt-1 text-amber-200">{x.issues.length} warnings: {x.issues.slice(0, 2).join(" ")}</p>}
            <p className="mt-0.5 break-all font-mono text-[10.5px] text-slate-500">SHA-256 {x.sha256}</p>
          </li>))}
        </ul>
      )}
    </div>
  );
}

function DwgTab({ plant }: { plant: string }) {
  const [d, setD] = useState<J | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const load = useCallback(() => { get(`/api/plant/${plant}/eng/drawings`).then(setD).catch((e) => setErr(e.message)); }, [plant]);
  useEffect(() => { load(); }, [load]);
  const upload = async (f: File) => {
    setBusy(true); setErr(null);
    const fd = new FormData(); fd.append("kind", "drawing"); fd.append("file", f);
    try { const r = await fetch(`/api/plant/${plant}/uploads`, { method: "POST", body: fd, credentials: "same-origin" }); if (!r.ok) setErr((await r.json().catch(() => null))?.detail ?? "Upload failed."); } catch { setErr("Upload failed."); }
    setBusy(false); load();
  };
  return (
    <div>
      <div className="flex flex-wrap items-center gap-2">
        <p className="min-w-0 flex-1 text-[12.5px] text-slate-400">Each drawing is checked for its title block, its revision against the released BOM, missing tolerances, and its tolerances against the control-plan limits the plant enforces.
          Upload a drawing (PDF, scan or photo) and the vision model reads the title block, dimensions and GD&amp;T.</p>
        <label className={`${btn} cursor-pointer bg-sky-500 text-slate-950`}>{busy ? "Reading…" : "Upload a drawing"}
          <input type="file" accept=".pdf,image/jpeg,image/png,image/webp" className="hidden" disabled={busy} onChange={(e) => { const f = e.target.files?.[0]; if (f) upload(f); e.target.value = ""; }} />
        </label>
      </div>
      <Err e={err} />
      <div className="mt-3 space-y-3">{d?.drawings.map((w: J) => <Drawing key={w.no + (w.upload_id ?? "")} plant={plant} w={w} />)}</div>
    </div>
  );
}

function Drawing({ plant, w }: { plant: string; w: J }) {
  const [vals, setVals] = useState<Record<string, string>>({});
  const [res, setRes] = useState<J | null>(null);
  const measure = async () => {
    const values = Object.fromEntries(Object.entries(vals).filter(([, v]) => v !== "" && !isNaN(Number(v))).map(([k, v]) => [k, Number(v)]));
    try { setRes(await get(`/api/plant/${plant}/eng/drawings/${encodeURIComponent(w.no)}/measure`, { method: "POST", body: JSON.stringify({ values }) })); } catch { setRes(null); }
  };
  const tol = (x: J) => x.lo == null && x.hi == null ? "no tolerance" : x.lo == null ? `≤ ${x.hi}` : x.hi == null ? `≥ ${x.lo}` : `${x.lo} – ${x.hi}`;
  return (
    <article className="rounded-xl border border-slate-800 bg-slate-900/60 p-3">
      <div className="flex flex-wrap items-center gap-2">
        <h3 className="text-[14px] font-semibold">{w.no} rev {w.rev || "?"} · {w.title}</h3><Chip s={w.check.status} />
        <span className="text-[11.5px] text-slate-500">{w.source === "upload" ? `Uploaded, read by the vision model${w.confidence ? ` (${Math.round(w.confidence * 100)}%)` : ""}` : "From PLM"}</span>
      </div>
      {w.dims?.length > 0 && (
        <p className="mt-1 text-[12px] text-slate-400">Part {w.pn || "assembly"} · {w.material || "no material"} · scale {w.scale || "–"} · drawn {w.drawn || "–"} · checked {w.checked || <span className="text-red-300">blank</span>} · approved {w.approved || <span className="text-red-300">blank</span>} · {w.date || "no date"}</p>
      )}
      {w.dims?.length > 0 && (
        <div className="twin-scroll mt-2 overflow-x-auto rounded-lg border border-slate-800">
          <table className="w-full min-w-[640px] text-left text-[12px]">
            <thead className="bg-slate-900 text-slate-400"><tr><th className="px-2.5 py-1.5 font-medium">Feature</th><th className="px-2.5 py-1.5 font-medium">GD&amp;T</th><th className="px-2.5 py-1.5 font-medium">Tolerance</th><th className="px-2.5 py-1.5 font-medium">Class</th>{w.source !== "upload" && <th className="px-2.5 py-1.5 font-medium">Measured</th>}</tr></thead>
            <tbody>{w.dims.map((x: J) => {
              const r = res?.results?.find((y: J) => y.id === x.id);
              return (
                <tr key={x.id} className="border-t border-slate-800">
                  <td className="px-2.5 py-1.5 text-slate-200">{x.feature}</td><td className="px-2.5 py-1.5 text-slate-200">{x.gdt || "–"}</td>
                  <td className="px-2.5 py-1.5 tabular-nums text-slate-300">{tol(x)} {x.unit}</td><td className="px-2.5 py-1.5">{x.sc ? <Chip s="medium">{x.sc}</Chip> : "–"}</td>
                  {w.source !== "upload" && <td className="px-2.5 py-1.5"><span className="flex items-center gap-1.5">
                    <input aria-label={`Measured ${x.feature}`} inputMode="decimal" value={vals[x.id] ?? ""} onChange={(e) => setVals({ ...vals, [x.id]: e.target.value })} className="w-20 rounded border border-slate-700 bg-slate-950 px-1.5 py-0.5 text-[12px]" />
                    {r && <Chip s={r.ok ? "pass" : "fail"}>{r.ok ? "In" : "Out"}</Chip>}</span></td>}
                </tr>);
            })}</tbody>
          </table>
        </div>
      )}
      {w.source !== "upload" && w.dims?.length > 0 && <button type="button" onClick={measure} className={`${btn} mt-2 border border-slate-700 text-slate-200`}>Check measurements</button>}
      {w.check.findings.length > 0 && (
        <ul className="mt-2 space-y-1">{w.check.findings.map((f: J, i: number) => <li key={i} className="flex gap-2 text-[12.5px] text-slate-200"><Chip s={f.level}>{f.area}</Chip>{f.text}</li>)}</ul>
      )}
    </article>
  );
}

function AskTab({ plant, kind, ai }: { plant: string; kind: string; ai: boolean }) {
  const [q, setQ] = useState("");
  const [a, setA] = useState<J | null>(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const ask = async (text: string) => {
    setQ(text); setBusy(true); setErr(null);
    try { setA(await get(`/api/plant/${plant}/eng/search`, { method: "POST", body: JSON.stringify({ q: text }) })); } catch (e) { setErr((e as Error).message); }
    setBusy(false);
  };
  return (
    <div>
      <form onSubmit={(e) => { e.preventDefault(); if (q.trim()) ask(q.trim()); }} className="flex gap-2">
        <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Ask about a part, a torque, a tolerance, a procedure…" aria-label="Question" className="min-w-0 flex-1 rounded-md border border-slate-700 bg-slate-950 px-3 py-2 text-[14px]" />
        <button type="submit" disabled={busy || !q.trim()} className={`${btn} bg-sky-500 text-slate-950`}>{busy ? "Searching…" : "Ask"}</button>
      </form>
      <div className="mt-2 flex flex-wrap gap-1.5">{(ASK[kind] ?? []).map((s) => <button key={s} type="button" onClick={() => ask(s)} className="rounded-full border border-slate-700 px-2.5 py-1 text-[12px] text-slate-300 hover:border-sky-400">{s}</button>)}</div>
      <p className="mt-2 text-[12px] text-slate-500">Searches specifications, drawings, SOPs, PFMEA, PPAP records and the control plan. {ai ? "Claude writes the answer from the sources it cites." : "Shows the best matching passage; with a model key, Claude writes the answer from cited sources."}</p>
      <Err e={err} />
      {a && (
        <div className="mt-3 rounded-xl border border-slate-700 bg-slate-900/70 p-3">
          <p className="text-[14px] text-slate-100">{a.answer}</p>
          {a.applies_to && <p className="mt-1 text-[12px] text-slate-400">Applies to: {a.applies_to}</p>}
          {a.conflict && <p className="mt-1 text-[12.5px] text-amber-200">Sources disagree: {a.conflict}</p>}
          <p className="mt-1 text-[12px] text-sky-300">Cited: {a.cites.join(", ")}</p>
          {a.hits?.length > 0 && (
            <ul className="mt-2 space-y-1 border-t border-slate-800 pt-2">{a.hits.map((h: J) => (
              <li key={h.id} className="text-[12px] text-slate-400"><span className="font-semibold text-slate-200">{h.id}</span> · {h.kind} · {h.title}: {h.best}</li>
            ))}</ul>
          )}
        </div>
      )}
    </div>
  );
}

function WiTab({ plant, sum }: { plant: string; sum: J }) {
  const opts = variantOpts(sum);
  const stations = sum.stations.filter((s: J) => s.has_parts);
  const first = sum.ecos[0]?.station ?? stations[0]?.id;
  const [v, setV] = useState(opts.find((o: J) => o.label.includes("released"))?.id ?? opts[0]?.id);
  const [st, setSt] = useState(first);
  const [capa, setCapa] = useState(true);
  const [d, setD] = useState<J | null>(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const go = async () => {
    setBusy(true); setErr(null);
    const [variant, rev] = v.split(":");
    try { setD(await get(`/api/plant/${plant}/eng/assembly`, { method: "POST", body: JSON.stringify({ variant, rev, station: st, capa }) })); } catch (e) { setErr((e as Error).message); }
    setBusy(false);
  };
  const KIND: Record<string, string> = { safety: "Safety", capa: "New control", pick: "Pick", fit: "Fit", inspect: "Check" };
  return (
    <div>
      <p className="text-[12.5px] text-slate-400">Drafted from the BOM lines fitted at the station, the specifications and the control plan, then checked by a validator for missing parts, torques, checks, safety steps and open changes. A draft waits for sign-off.</p>
      <div className="mt-2 flex flex-wrap items-end gap-3">
        <label className="text-[12px] text-slate-400">Variant<select value={v} onChange={(e) => setV(e.target.value)} className={sel}>{opts.map((o: J) => <option key={o.id} value={o.id}>{o.label}</option>)}</select></label>
        <label className="text-[12px] text-slate-400">Station<select value={st} onChange={(e) => setSt(e.target.value)} className={sel}>{stations.map((s: J) => <option key={s.id} value={s.id}>{s.name}</option>)}</select></label>
        <label className="flex items-center gap-2 pb-1.5 text-[12.5px] text-slate-300"><input type="checkbox" checked={capa} onChange={(e) => setCapa(e.target.checked)} /> Include the corrective action from the CAPA</label>
        <button type="button" onClick={go} disabled={busy} className={`${btn} bg-sky-500 text-slate-950`}>{busy ? "Drafting…" : "Draft instructions"}</button>
      </div>
      <Err e={err} />
      {d && (
        <div className="mt-3">
          <p className="flex flex-wrap items-center gap-2 text-[13.5px] font-semibold">{d.name} · {d.variant} rev {d.rev} <Chip s={d.flags.some((f: J) => f.level === "high") ? "fail" : "warn"}>{d.status}</Chip>
            <span className="text-[11.5px] font-normal text-slate-500">{d.mode === "claude" ? "Worded by Claude, checked by the validator" : "Drafted from the records, checked by the validator"} · sources {d.sources.join(", ") || "BOM and control plan"}</span></p>
          <ol className="mt-2 space-y-1.5">{d.steps.map((s: J, i: number) => (
            <li key={i} className={`flex gap-3 rounded-lg border px-3 py-2 text-[13px] ${s.kind === "capa" ? "border-amber-500/60 bg-amber-500/10" : "border-slate-800 bg-slate-900/60"}`}>
              <span className="w-5 shrink-0 text-right font-semibold tabular-nums text-slate-400">{i + 1}</span>
              <span className="w-20 shrink-0 text-[11.5px] font-semibold uppercase tracking-wide text-slate-500">{KIND[s.kind] ?? s.kind}</span>
              <span className="text-slate-100">{s.text}{s.refs?.length > 0 && <span className="ml-1 text-[11.5px] text-slate-500">[{s.refs.join(", ")}]</span>}</span>
            </li>))}
          </ol>
          <h3 className="mt-3 text-[13px] font-semibold text-slate-300">Validator</h3>
          {d.flags.length === 0 ? <p className="mt-1 text-[12.5px] text-emerald-300">Every BOM part, torque, check and safety step is in the draft.</p> :
            <ul className="mt-1 space-y-1">{d.flags.map((f: J, i: number) => <li key={i} className="flex gap-2 text-[12.5px] text-slate-200"><Chip s={f.level}>{f.level}</Chip>{f.text}</li>)}</ul>}
          <Approvals key={d.item + JSON.stringify(d.approvals)} plant={plant} item={d.item} initial={d.approvals} />
        </div>
      )}
    </div>
  );
}

function ReviewTab({ plant, sum }: { plant: string; sum: J }) {
  const opts = variantOpts(sum);
  const [v, setV] = useState(opts[opts.length - 1]?.id);
  const [d, setD] = useState<J | null>(null);
  const [err, setErr] = useState<string | null>(null);
  useEffect(() => { const [a, b] = v.split(":"); get(`/api/plant/${plant}/eng/review?variant=${a}&rev=${b}`).then(setD).catch((e) => setErr(e.message)); }, [plant, v]);
  return (
    <div>
      <p className="text-[12.5px] text-slate-400">Release gate before a BOM revision goes to the line: BOM, drawings, open changes, work instructions, special characteristics, PFMEA and sign-offs. The same checks feed APQP and PPAP readiness.</p>
      <label className="mt-2 block text-[12px] text-slate-400">Release package<select value={v} onChange={(e) => setV(e.target.value)} className={sel}>{opts.map((o: J) => <option key={o.id} value={o.id}>{o.label}</option>)}</select></label>
      <Err e={err} />
      {d && (
        <>
          <p className="mt-3 flex items-center gap-2 text-[15px] font-semibold">{d.verdict} <Chip s={d.verdict === "Ready" ? "pass" : d.verdict === "Not ready" ? "fail" : "warn"}>{d.summary}</Chip></p>
          <div className="twin-scroll mt-2 overflow-x-auto rounded-lg border border-slate-800">
            <table className="w-full min-w-[640px] text-left text-[12.5px]">
              <thead className="bg-slate-900 text-slate-400"><tr><th className="px-3 py-2 font-medium">Check</th><th className="px-3 py-2 font-medium">Result</th><th className="px-3 py-2 font-medium">Detail</th><th className="px-3 py-2 font-medium">Owner</th></tr></thead>
              <tbody>{d.checks.map((c: J) => (
                <tr key={c.check} className="border-t border-slate-800 align-top"><td className="px-3 py-2 font-semibold text-slate-100">{c.check}</td><td className="px-3 py-2"><Chip s={c.status} /></td><td className="px-3 py-2 text-slate-300">{c.detail}</td><td className="px-3 py-2 text-slate-400">{c.owner}</td></tr>
              ))}</tbody>
            </table>
          </div>
          <Approvals key={d.item + JSON.stringify(d.approvals)} plant={plant} item={d.item} initial={d.approvals} />
        </>
      )}
    </div>
  );
}
