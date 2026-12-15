"use client";
// "Your plants": the plants this workspace has built, and the builder. A plant starts from the car, tractor or backhoe
// line; the client renames, removes, reorders or adds stations (with a machine kind and a measured parameter), and the
// server runs the simulator on that line: synthetic records, the 3D twin and the investigation all follow it.
import { useCallback, useEffect, useState } from "react";
import { createPortal } from "react-dom";
import { go } from "@/lib/nav";
import { loadPlant, ws, type TemplateStation, type WsPlant } from "@/lib/workspace";
import { TeamButton } from "./Team";

type Row = { key: number; from_id: string | null; name: string; shop: string; kind: string; required: string | null;
  measure: { label: string; unit: string; lo: string; hi: string } | null; tmplMeasure: TemplateStation["measure"] };
const ink = "text-[#14181d]", muted = "text-[#6b737d]";
const field = "mt-1 block w-full rounded-md border border-[#c9ced5] bg-white px-2.5 py-1.5 text-[14px] text-[#14181d] focus-visible:outline focus-visible:outline-2 focus-visible:outline-[#f5a524]";
const btnDark = "rounded-lg bg-[#14181d] px-4 py-2 text-[14px] font-semibold text-white hover:bg-[#2a313a] disabled:opacity-50 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#f5a524]";
const btnLight = "rounded-lg border border-[#c9ced5] bg-white px-4 py-2 text-[14px] font-semibold text-[#14181d] hover:border-[#14181d] disabled:opacity-50";
const TPL_LABEL: Record<string, string> = { car: "Car assembly", tractor: "Tractor assembly", backhoe: "Backhoe loader" };

export function YourPlants() {
  const [plants, setPlants] = useState<WsPlant[] | null>(null);
  const [workspace, setWorkspace] = useState<string>("");
  const [open, setOpen] = useState(false);
  const [msg, setMsg] = useState<string | null>(null);
  const load = useCallback(() => { ws.me().then((j) => { setPlants(j.plants); setWorkspace(j.workspace); }).catch(() => setPlants(null)); }, []);
  useEffect(() => { load(); }, [load]);
  if (plants === null) return null; // the twin runs without the server (local preview)
  const del = async (p: WsPlant) => {
    if (!window.confirm(`Delete ${p.name}? Its records, uploads and imports in this workspace are removed.`)) return;
    await ws.remove(p.id).catch(() => undefined); load();
  };
  const reset = async () => {
    if (!window.confirm("Clear this workspace's uploads, imports, sign-offs, connections and ServiceNow records? Plants stay.")) return;
    const r = await ws.reset().catch(() => null);
    setMsg(r ? `Cleared ${r.removed} items from workspace ${r.workspace}.` : "Could not clear the workspace.");
  };
  return (
    <section id="your-plants" aria-labelledby="yours-h" className="py-12">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h2 id="yours-h" className="text-[28px] font-semibold tracking-tight">Your plants</h2>
          <p className={`mt-1 max-w-xl text-[15px] ${muted}`}>Lay out your own line, with as many or as few machines as it has. Workspace <b className={ink}>{workspace}</b>: only people from your organisation see what you build, upload and import here.</p>
        </div>
        <div className="flex gap-4"><TeamButton />
        <button type="button" onClick={reset} className="text-[13px] font-semibold text-[#4a525c] underline decoration-[#c9ced5] underline-offset-4 hover:text-[#14181d]">Clear workspace data</button></div>
      </div>
      {msg && <p className={`mt-2 text-[13px] ${muted}`}>{msg}</p>}
      <div className="mt-6 grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
        {plants.map((p) => (
          <article key={p.id} className="flex flex-col rounded-2xl border border-[#d9dde2] bg-white p-5">
            <div className="flex items-baseline justify-between gap-3">
              <h3 className={`text-xl font-semibold ${ink}`}>{p.name}</h3>
              <span className={`text-xs font-medium ${muted}`}>{p.stations} stations</span>
            </div>
            <p className={`mt-0.5 text-sm ${muted}`}>{TPL_LABEL[p.template]}{p.location ? ` · ${p.location}` : ""}</p>
            <p className={`mt-3 text-[13px] ${muted}`}>Built by {p.created_by} on {p.created_at}. Synthetic records until your own are connected.</p>
            <div className="mt-auto flex gap-2 pt-4">
              <button type="button" onClick={async () => { await loadPlant(p.id); go(p.id); }} className={btnDark}>Open the 3D twin</button>
              <button type="button" onClick={() => del(p)} className={btnLight}>Delete</button>
            </div>
          </article>
        ))}
        <button type="button" onClick={() => setOpen(true)} className="flex min-h-[180px] flex-col justify-center rounded-2xl border border-dashed border-[#9aa2ab] p-6 text-left hover:border-[#14181d] focus-visible:outline focus-visible:outline-2 focus-visible:outline-[#f5a524]">
          <span className={`text-lg font-semibold ${ink}`}>Add your plant</span>
          <span className={`mt-1.5 text-[15px] leading-relaxed ${muted}`}>Start from a car, tractor or backhoe line, then rename, remove, reorder or add machines to match yours.</span>
        </button>
      </div>
      {open && createPortal(<Builder onClose={() => setOpen(false)} onBuilt={load} />, document.body)}
    </section>
  );
}

function Builder({ onClose, onBuilt }: { onClose: () => void; onBuilt: () => void }) {
  const [tpl, setTpl] = useState<"car" | "tractor" | "backhoe">("tractor");
  const [name, setName] = useState("");
  const [location, setLocation] = useState("");
  const [rows, setRows] = useState<Row[]>([]);
  const [kinds, setKinds] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [done, setDone] = useState<{ id: string; name: string; stations: number; batches: number; readings: number; tags: number } | null>(null);
  const [seq, setSeq] = useState(1000);
  useEffect(() => { const k = (e: KeyboardEvent) => e.key === "Escape" && onClose(); addEventListener("keydown", k); return () => removeEventListener("keydown", k); }, [onClose]);
  useEffect(() => {
    ws.template(tpl).then((t) => {
      setKinds(t.kinds);
      setRows(t.stations.map((s, i) => ({ key: i, from_id: s.id, name: s.name, shop: s.shop, kind: s.kind, required: s.required, measure: null, tmplMeasure: s.measure })));
    }).catch((e) => setErr(e.message));
  }, [tpl]);
  const upd = (k: number, patch: Partial<Row>) => setRows(rows.map((r) => (r.key === k ? { ...r, ...patch } : r)));
  const move = (i: number, d: -1 | 1) => {
    const j = i + d;
    if (j < 0 || j >= rows.length - 1 || i === rows.length - 1) return; // shipping stays last
    const next = [...rows]; [next[i], next[j]] = [next[j], next[i]]; setRows(next);
  };
  const add = (i: number) => {
    const shop = rows[i]?.shop ?? "Assembly";
    const at = Math.min(i + 1, rows.length - 1);
    setRows([...rows.slice(0, at), { key: seq, from_id: null, name: "", shop, kind: "manual", required: null, measure: { label: "", unit: "", lo: "", hi: "" }, tmplMeasure: null }, ...rows.slice(at)]);
    setSeq(seq + 1);
  };
  const build = async () => {
    setErr(null);
    if (name.trim().length < 2) { setErr("Give the plant a name."); return; }
    const bad = rows.find((r) => !r.name.trim());
    if (bad) { setErr("Every station needs a name."); return; }
    const n = (v: string) => (v.trim() === "" ? null : Number(v));
    const stations = rows.map((r) => ({ from_id: r.from_id, name: r.name.trim(), shop: r.shop.trim(), kind: r.kind,
      measure: !r.from_id && r.measure && r.measure.label.trim() && (r.measure.lo !== "" || r.measure.hi !== "") ? { label: r.measure.label.trim(), unit: r.measure.unit.trim(), lo: n(r.measure.lo), hi: n(r.measure.hi) } : null }));
    setBusy(true);
    try { const r = await ws.create({ name: name.trim(), template: tpl, location: location.trim(), stations }); setDone(r); onBuilt(); }
    catch (e) { setErr((e as Error).message); }
    setBusy(false);
  };
  const cell = "rounded border border-[#c9ced5] bg-white px-1.5 py-1 text-[13px] text-[#14181d]";
  return (
    <div className="fixed inset-0 z-[60] flex items-center justify-center bg-[#14181d]/60 p-3" role="dialog" aria-modal="true" aria-label="Add your plant">
      <div className="flex max-h-[92dvh] w-[min(1060px,100%)] flex-col overflow-hidden rounded-2xl bg-[#f6f7f9] shadow-2xl">
        <header className="flex items-start justify-between gap-3 border-b border-[#d9dde2] bg-white px-5 py-3">
          <div>
            <h2 className={`text-lg font-semibold ${ink}`}>Add your plant</h2>
            <p className={`text-[13px] ${muted}`}>Lay out the line as it is on your floor. The twin, the records and the AI investigation follow your stations. Records are synthetic until your systems are connected.</p>
          </div>
          <button type="button" onClick={onClose} aria-label="Close" className="rounded-md border border-[#c9ced5] px-2.5 py-1 text-[#4a525c] hover:text-[#14181d]">×</button>
        </header>
        <div className="min-h-0 flex-1 overflow-y-auto px-5 py-4">
          {done ? (
            <div className="rounded-xl border border-emerald-300 bg-emerald-50 p-4">
              <p className={`text-[16px] font-semibold ${ink}`}>{done.name} is ready.</p>
              <p className="mt-1 text-[14px] text-[#2b3138]">{done.stations} stations, {done.batches} batches of synthetic records, {done.readings.toLocaleString("en-IN")} machine readings on {done.tags} tags, one hidden fault to investigate.</p>
              <div className="mt-3 flex gap-2">
                <button type="button" onClick={async () => { await loadPlant(done.id); onClose(); go(done.id); }} className={btnDark}>Open the 3D twin</button>
                <button type="button" onClick={onClose} className={btnLight}>Close</button>
              </div>
            </div>
          ) : (
            <>
              <div className="grid gap-3 sm:grid-cols-[1fr_1fr_2fr]">
                <label className={`text-[13px] font-medium ${muted}`}>Plant name<input value={name} onChange={(e) => setName(e.target.value)} placeholder="Pune tractor line 2" className={field} /></label>
                <label className={`text-[13px] font-medium ${muted}`}>Location<input value={location} onChange={(e) => setLocation(e.target.value)} placeholder="Pune" className={field} /></label>
                <div className={`text-[13px] font-medium ${muted}`}>Start from
                  <div className="mt-1 flex gap-1.5">
                    {(["car", "tractor", "backhoe"] as const).map((t) => (
                      <button key={t} type="button" aria-pressed={tpl === t} onClick={() => setTpl(t)}
                        className={`flex-1 rounded-md border px-2 py-1.5 text-[13.5px] font-semibold ${tpl === t ? "border-[#14181d] bg-[#14181d] text-white" : "border-[#c9ced5] bg-white text-[#14181d] hover:border-[#14181d]"}`}>{TPL_LABEL[t]}</button>
                    ))}
                  </div>
                </div>
              </div>
              <div className="mt-4 overflow-x-auto rounded-xl border border-[#d9dde2] bg-white">
                <table className="w-full min-w-[860px] text-left text-[13px]">
                  <thead className={`bg-[#f0f2f4] ${muted}`}><tr>
                    <th className="w-8 px-2 py-2 font-medium">#</th><th className="px-2 py-2 font-medium">Station</th><th className="px-2 py-2 font-medium">Shop</th>
                    <th className="px-2 py-2 font-medium">Machine</th><th className="px-2 py-2 font-medium">Measured parameter and limits</th><th className="w-40 px-2 py-2 font-medium" />
                  </tr></thead>
                  <tbody>{rows.map((r, i) => (
                    <tr key={r.key} className={`border-t border-[#e6e9ec] align-top ${r.from_id ? "" : "bg-amber-50/60"}`}>
                      <td className={`px-2 py-1.5 tabular-nums ${muted}`}>{i + 1}</td>
                      <td className="px-2 py-1.5"><input aria-label={`Station ${i + 1} name`} value={r.name} onChange={(e) => upd(r.key, { name: e.target.value })} placeholder="New station" className={`${cell} w-52`} />
                        {r.required && <p className="mt-0.5 text-[11.5px] text-[#8a5a00]">Keep: {r.required}</p>}</td>
                      <td className="px-2 py-1.5"><input aria-label={`Station ${i + 1} shop`} value={r.shop} onChange={(e) => upd(r.key, { shop: e.target.value })} className={`${cell} w-32`} /></td>
                      <td className="px-2 py-1.5"><select aria-label={`Station ${i + 1} machine`} value={r.kind} onChange={(e) => upd(r.key, { kind: e.target.value })} className={cell}>
                        {Object.entries(kinds).map(([k, l]) => <option key={k} value={k}>{l}</option>)}</select></td>
                      <td className="px-2 py-1.5">
                        {r.from_id ? (r.tmplMeasure ? <span className="text-[12.5px] text-[#2b3138]">{r.tmplMeasure.label}{r.tmplMeasure.lo != null || r.tmplMeasure.hi != null ? `: ${r.tmplMeasure.lo ?? ""}–${r.tmplMeasure.hi ?? ""} ${r.tmplMeasure.unit}` : ""}</span> : <span className={`text-[12.5px] ${muted}`}>Checked by the operator</span>) : (
                          <span className="flex flex-wrap gap-1">
                            <input aria-label="Parameter" value={r.measure?.label ?? ""} onChange={(e) => upd(r.key, { measure: { ...r.measure!, label: e.target.value } })} placeholder="Parameter, e.g. Brake pedal travel" className={`${cell} w-48`} />
                            <input aria-label="Unit" value={r.measure?.unit ?? ""} onChange={(e) => upd(r.key, { measure: { ...r.measure!, unit: e.target.value } })} placeholder="unit" className={`${cell} w-14`} />
                            <input aria-label="Lower limit" value={r.measure?.lo ?? ""} onChange={(e) => upd(r.key, { measure: { ...r.measure!, lo: e.target.value } })} placeholder="min" inputMode="decimal" className={`${cell} w-16`} />
                            <input aria-label="Upper limit" value={r.measure?.hi ?? ""} onChange={(e) => upd(r.key, { measure: { ...r.measure!, hi: e.target.value } })} placeholder="max" inputMode="decimal" className={`${cell} w-16`} />
                          </span>)}
                      </td>
                      <td className="whitespace-nowrap px-2 py-1.5 text-right">
                        <button type="button" aria-label="Move up" disabled={i === 0 || i === rows.length - 1} onClick={() => move(i, -1)} className="rounded px-1.5 py-0.5 text-[#4a525c] hover:bg-[#eef0f2] disabled:opacity-30">↑</button>
                        <button type="button" aria-label="Move down" disabled={i >= rows.length - 2} onClick={() => move(i, 1)} className="rounded px-1.5 py-0.5 text-[#4a525c] hover:bg-[#eef0f2] disabled:opacity-30">↓</button>
                        <button type="button" onClick={() => add(i)} disabled={i === rows.length - 1} className="rounded px-1.5 py-0.5 text-[12.5px] font-semibold text-[#14181d] hover:bg-[#eef0f2] disabled:opacity-30">+ Add below</button>
                        <button type="button" aria-label="Remove station" disabled={!!r.required} onClick={() => setRows(rows.filter((x) => x.key !== r.key))} className="rounded px-1.5 py-0.5 text-[#b42318] hover:bg-red-50 disabled:opacity-30">✕</button>
                      </td>
                    </tr>))}
                  </tbody>
                </table>
              </div>
              <p className={`mt-2 text-[12.5px] ${muted}`}>{rows.length} stations (5 to 40). New stations are shaded; give one a parameter with limits and it gets a tag with readings for every batch. The stations marked Keep hold the line&apos;s hidden fault and its check; rename them to your names.</p>
              {err && <p className="mt-3 rounded-lg border border-red-300 bg-red-50 px-3 py-2 text-[13.5px] text-red-800">{err}</p>}
            </>
          )}
        </div>
        {!done && (
          <footer className="flex items-center justify-end gap-2 border-t border-[#d9dde2] bg-white px-5 py-3">
            <button type="button" onClick={onClose} className={btnLight}>Cancel</button>
            <button type="button" onClick={build} disabled={busy || rows.length < 5 || rows.length > 40} className={btnDark}>{busy ? "Building…" : "Build the plant"}</button>
          </footer>
        )}
      </div>
    </div>
  );
}
