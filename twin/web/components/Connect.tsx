"use client";

// Connecting a station to its data: pick a source (Ignition, Kepware OPC UA, MQTT Sparkplug, SAP, MES database),
// choose tags or tables, test the connection against the plant database, and see real rows come back.
// Also the station's OEE card and the "raise in ServiceNow" button.
import { useEffect, useState } from "react";
import { createPortal } from "react-dom";
import { plantApi, type Source, type Conn, type Oee } from "@/lib/live";
import type { PlantId } from "@/lib/plants";

const TYPE_ICON: Record<string, string> = { ignition: "⚙", opcua: "⛓", mqtt: "📡", sap: "▦", postgres: "🗄", servicenow: "🛠", camera: "📷" };
const btn = "rounded-md px-3 py-1.5 text-sm font-semibold focus-visible:outline focus-visible:outline-2 focus-visible:outline-sky-400 disabled:opacity-50";
const pct = (v: number) => `${(v * 100).toFixed(1)}%`;

export function StationData({ plant, station, name }: { plant: PlantId; station: string; name: string }) {
  const [conns, setConns] = useState<Conn[] | null>(null);
  const [oee, setOee] = useState<Oee | null>(null);
  const [open, setOpen] = useState(false);
  const [offline, setOffline] = useState(false);
  useEffect(() => {
    let live = true;
    setConns(null); setOee(null); setOffline(false);
    plantApi.sources(plant, station).then((r) => live && setConns(r.connections)).catch(() => live && setOffline(true));
    plantApi.oee(plant, station).then((r) => live && setOee(r)).catch(() => {});
    return () => { live = false; };
  }, [plant, station]);

  const last = oee?.shifts[0];
  return (
    <section className="mt-4 rounded-lg border border-slate-700 bg-slate-900/60 p-3">
      <div className="flex items-center justify-between gap-2">
        <h3 className="text-[13px] font-semibold text-slate-100">Data sources</h3>
        {conns && conns.length > 0 && <span className="rounded-full bg-emerald-500/15 px-2 py-0.5 text-[11px] font-semibold text-emerald-300">● Connected · {conns.length}</span>}
      </div>
      {offline ? (
        <p className="mt-1.5 text-[13px] text-slate-400">The plant database is not reachable from this page.</p>
      ) : conns === null ? (
        <p className="mt-1.5 text-[13px] text-slate-500">Checking…</p>
      ) : conns.length === 0 ? (
        <p className="mt-1.5 text-[13px] text-slate-400">Not connected yet. Connect this station to Ignition tags, Kepware, MQTT, SAP, ServiceNow, a camera or the MES database.</p>
      ) : (
        <ul className="mt-2 space-y-1">
          {conns.map((c) => (
            <li key={c.source_type} className="flex items-center gap-2 text-[12.5px]">
              <span aria-hidden>{TYPE_ICON[c.source_type]}</span>
              <span className="font-medium text-slate-200">{LABEL[c.source_type] ?? c.source_type}</span>
              <span className="truncate text-slate-500">{c.endpoint}</span>
            </li>
          ))}
        </ul>
      )}
      {!offline && <button type="button" onClick={() => setOpen(true)} className={`${btn} mt-2.5 w-full bg-sky-500 text-slate-950 hover:bg-sky-400`}>Connect data source</button>}

      {last && (
        <div className="mt-3 border-t border-slate-800 pt-2.5">
          <div className="flex items-baseline justify-between">
            <h3 className="text-[13px] font-semibold text-slate-100">OEE · last shift</h3>
            <span className="text-[11px] text-slate-500">{oee!.source}</span>
          </div>
          <div className="mt-1.5 grid grid-cols-4 gap-1.5 text-center">
            {([["OEE", last.oee], ["Availability", last.availability], ["Performance", last.performance], ["Quality", last.quality]] as [string, number][]).map(([k, v]) => (
              <div key={k} className="rounded bg-slate-800/80 px-1 py-1.5">
                <p className={`text-[15px] font-semibold tabular-nums ${k === "OEE" ? (v >= 0.85 ? "text-emerald-300" : v >= 0.75 ? "text-amber-300" : "text-red-300") : "text-slate-100"}`}>{pct(v)}</p>
                <p className="text-[10.5px] text-slate-400">{k}</p>
              </div>
            ))}
          </div>
          {oee!.downtime.length > 0 && <p className="mt-1.5 text-[12px] text-slate-400">Downtime: {oee!.downtime.map((d) => `${d.reason} ${d.minutes} min`).join(" · ")}</p>}
        </div>
      )}
      {open && createPortal(<Wizard plant={plant} station={station} name={name} onClose={(c) => { setOpen(false); if (c) setConns(c); }} />, document.body)}
    </section>
  );
}

const LABEL: Record<string, string> = { ignition: "Ignition tags", opcua: "Kepware / OPC UA", mqtt: "MQTT Sparkplug B", sap: "SAP S/4HANA", postgres: "MES / LIMS database", servicenow: "ServiceNow", camera: "Camera" };

function Wizard({ plant, station, name, onClose }: { plant: PlantId; station: string; name: string; onClose: (c?: Conn[]) => void }) {
  const [sources, setSources] = useState<Source[]>([]);
  const [type, setType] = useState<string | null>(null);
  const [items, setItems] = useState<string[]>([]);
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<Awaited<ReturnType<typeof plantApi.connect>> | null>(null);
  const [err, setErr] = useState<string | null>(null);
  useEffect(() => { plantApi.sources(plant, station).then((r) => setSources(r.sources)).catch(() => setErr("Could not load the sources.")); }, [plant, station]);
  const src = sources.find((s) => s.type === type);
  const step = result ? 3 : type ? 2 : 1;

  const test = async () => {
    if (!type) return;
    setBusy(true); setErr(null);
    try { setResult(await plantApi.connect(plant, station, type, items)); } catch { setErr("The connection test failed. Try again."); }
    setBusy(false);
  };

  return (
    <div className="fixed inset-0 z-[60] flex items-center justify-center bg-slate-950/70 p-3 backdrop-blur-sm" role="dialog" aria-modal="true" aria-label={`Connect ${name} to a data source`}>
      <div className="flex max-h-[88dvh] w-[min(720px,100%)] flex-col overflow-hidden rounded-2xl border border-slate-700 bg-slate-950 text-slate-100 shadow-2xl">
        <header className="flex items-start justify-between gap-3 border-b border-slate-800 px-5 py-3.5">
          <div>
            <p className="text-xs font-semibold text-sky-300">Step {step} of 3 · {step === 1 ? "Choose a source" : step === 2 ? "Choose tags or tables" : "Connected"}</p>
            <h2 className="text-lg font-semibold">Connect {name}</h2>
          </div>
          <button type="button" onClick={() => onClose(result?.connections)} aria-label="Close" className="rounded-md border border-slate-700 px-2.5 py-1 text-slate-300 hover:text-white">×</button>
        </header>
        <div className="twin-scroll min-h-0 flex-1 overflow-y-auto px-5 py-4">
          {err && <p className="mb-3 rounded border border-red-700/60 bg-red-500/10 px-3 py-2 text-sm text-red-200">{err}</p>}
          {step === 1 && (
            <div className="grid gap-2.5 sm:grid-cols-2">
              {sources.map((s) => (
                <button key={s.type} type="button" onClick={() => { setType(s.type); setItems(s.items.slice(0, 3).map((i) => i.id)); }}
                  className="rounded-xl border border-slate-700 bg-slate-900 p-3.5 text-left hover:border-sky-400 focus-visible:outline focus-visible:outline-2 focus-visible:outline-sky-400">
                  <p className="flex items-center gap-2 text-[15px] font-semibold"><span aria-hidden>{TYPE_ICON[s.type]}</span>{s.label}</p>
                  <p className="mt-1 text-[12.5px] text-slate-400">{s.system}</p>
                  <p className="mt-1.5 truncate font-mono text-[11px] text-slate-500">{s.endpoint}</p>
                </button>
              ))}
              {sources.length === 0 && !err && <p className="text-sm text-slate-400">Loading sources…</p>}
            </div>
          )}
          {step === 2 && src && (
            <div>
              <dl className="grid grid-cols-[auto_1fr] gap-x-4 gap-y-1 rounded-lg border border-slate-800 bg-slate-900 p-3 text-[13px]">
                <dt className="text-slate-400">Source</dt><dd>{src.label}</dd>
                <dt className="text-slate-400">Endpoint</dt><dd className="break-all font-mono text-[12px]">{src.endpoint}</dd>
                <dt className="text-slate-400">Access</dt><dd>{src.type === "servicenow" ? "Reads CIs, incidents and problems. Writes only a problem record, and only after an engineer approves." : "Read-only. Credentials stay in the key vault; nothing is written back."}</dd>
              </dl>
              {src.auth && src.auth.length > 0 && (
                <div className="mt-3 rounded-lg border border-slate-800 bg-slate-900/60 p-3">
                  <h3 className="text-[13px] font-semibold">{src.type === "servicenow" ? "How the OAuth connection works" : "Authentication"}</h3>
                  <ul className="mt-1.5 space-y-1">{src.auth.map((a) => <li key={a} className="break-words font-mono text-[11.5px] leading-snug text-slate-300">{a}</li>)}</ul>
                </div>
              )}
              <h3 className="mt-4 text-[13px] font-semibold">{src.type === "sap" || src.type === "postgres" ? "Tables" : src.type === "servicenow" ? "Records" : src.type === "camera" ? "When to keep a frame" : "Tags"} for this station</h3>
              <ul className="mt-2 space-y-1.5">
                {src.items.map((it) => (
                  <li key={it.id}>
                    <label className="flex cursor-pointer items-start gap-2.5 rounded-lg border border-slate-800 px-3 py-2 hover:border-slate-600">
                      <input type="checkbox" className="mt-1 accent-sky-400" checked={items.includes(it.id)} onChange={(e) => setItems((v) => e.target.checked ? [...v, it.id] : v.filter((x) => x !== it.id))} />
                      <span className="min-w-0"><span className="block break-all font-mono text-[12px] text-slate-100">{it.label}</span><span className="block text-[12px] text-slate-400">{it.detail}</span></span>
                    </label>
                  </li>
                ))}
              </ul>
            </div>
          )}
          {step === 3 && result && (
            <div>
              <p className="rounded-lg border border-emerald-700/60 bg-emerald-500/10 px-3 py-2 text-sm text-emerald-200">Connected to {result.source} · test query answered in {result.latency_ms} ms · {result.preview.rows.length} latest rows from {result.preview.source_table}</p>
              <div className="twin-scroll mt-3 overflow-x-auto rounded-lg border border-slate-800">
                <table className="w-full text-left text-[12px]">
                  <thead className="bg-slate-900 text-slate-400"><tr>{result.preview.cols.map((c) => <th key={c} className="whitespace-nowrap px-2.5 py-1.5 font-medium">{c}</th>)}</tr></thead>
                  <tbody>{result.preview.rows.map((r, i) => (
                    <tr key={i} className="border-t border-slate-800">{result.preview.cols.map((c) => <td key={c} className="whitespace-nowrap px-2.5 py-1.5 tabular-nums text-slate-200">{String(r[c] ?? "")}</td>)}</tr>
                  ))}</tbody>
                </table>
              </div>
              <p className="mt-3 text-[12.5px] text-slate-400">In a real plant this step uses the customer&apos;s own endpoint and a read-only account. Here the rows come from the demo plant database, built from the same simulation as the twin.</p>
            </div>
          )}
        </div>
        <footer className="flex items-center justify-between gap-2 border-t border-slate-800 px-5 py-3">
          <button type="button" onClick={() => { if (step === 3) { setResult(null); } else { setType(null); } }} disabled={step === 1} className={`${btn} border border-slate-700 text-slate-200`}>Back</button>
          {step === 2 && <button type="button" onClick={test} disabled={busy || items.length === 0} className={`${btn} bg-sky-500 text-slate-950`}>{busy ? "Testing…" : "Test and connect"}</button>}
          {step === 3 && <button type="button" onClick={() => onClose(result?.connections)} className={`${btn} bg-emerald-500 text-slate-950`}>Done</button>}
        </footer>
      </div>
    </div>
  );
}

export function RaiseServiceNow({ plant, title, description, lot, station }: { plant: PlantId; title: string; description: string; lot: string; station: string }) {
  const [rec, setRec] = useState<{ number: string; mode: string; link: string | null } | null>(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState(false);
  return (
    <div className="mt-4 rounded-lg border border-slate-700 bg-slate-900/60 p-3">
      <h3 className="text-[13px] font-semibold text-slate-100">ServiceNow</h3>
      {rec ? (
        <p className="mt-1.5 text-[13px] text-emerald-200">Problem {rec.number} raised{rec.mode === "mock" ? " (demo record; no ServiceNow instance is connected)" : ""}.{" "}
          {rec.link && <a href={rec.link} target="_blank" rel="noreferrer" className="underline">Open in ServiceNow</a>}</p>
      ) : (
        <>
          <p className="mt-1 text-[12.5px] text-slate-400">Raise the approved finding as a ServiceNow problem record, with the cause, the lots at risk and the evidence.</p>
          <button type="button" disabled={busy} onClick={async () => { setBusy(true); setErr(false); try { setRec(await plantApi.raise({ plant, short_description: title, description, lot, station })); } catch { setErr(true); } setBusy(false); }}
            className={`${btn} mt-2 bg-[#62d84e] text-slate-950 hover:brightness-110`}>{busy ? "Raising…" : "Raise in ServiceNow"}</button>
          {err && <p className="mt-1.5 text-[12px] text-red-300">Could not reach the service.</p>}
        </>
      )}
    </div>
  );
}
