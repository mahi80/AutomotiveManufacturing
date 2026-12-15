"use client";
// Real connections for the open plant: ServiceNow, SAP / OData, SQL databases, OPC UA (Ignition, Kepware) and REST APIs.
// Test before saving, browse what the system holds, preview rows, and pull them into the schemaless raw store.
import { useCallback, useEffect, useMemo, useState } from "react";
import { createPortal } from "react-dom";

type J = Record<string, any>; // eslint-disable-line @typescript-eslint/no-explicit-any
const btn = "rounded-md px-3 py-1.5 text-sm font-semibold focus-visible:outline focus-visible:outline-2 focus-visible:outline-sky-400 disabled:opacity-50";
const inp = "mt-1 block w-full rounded border border-slate-700 bg-slate-950 px-2 py-1.5 text-[13px] text-slate-100";
const STORE: Record<string, string> = { mongodb: "MongoDB", "postgresql-jsonb": "PostgreSQL (JSONB)", "sqlite-json": "local database (JSON)" };

async function call(url: string, init?: RequestInit) {
  const r = await fetch(url, { credentials: "same-origin", ...init, headers: typeof init?.body === "string" ? { "content-type": "application/json" } : undefined });
  const j = await r.json().catch(() => null);
  if (!r.ok) throw new Error(typeof j?.detail === "string" ? j.detail : `Request failed (${r.status})`);
  return j;
}

export function ConnectionsButton({ plant }: { plant: string }) {
  const [open, setOpen] = useState(false);
  return (
    <>
      <button type="button" onClick={() => setOpen(true)} className="rounded px-2.5 py-1.5 text-[13px] font-semibold text-slate-200 bg-slate-800 hover:bg-slate-700 hover:text-white lg:px-2 lg:py-1 lg:text-xs focus-visible:outline focus-visible:outline-2 focus-visible:outline-sky-400">
        Connections
      </button>
      {open && createPortal(<Panel plant={plant} onClose={() => setOpen(false)} />, document.body)}
    </>
  );
}

function Panel({ plant, onClose }: { plant: string; onClose: () => void }) {
  const [types, setTypes] = useState<J[]>([]);
  const [list, setList] = useState<J[]>([]);
  const [storeName, setStore] = useState("");
  const [sel, setSel] = useState<string | "new" | "raw" | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const load = useCallback(() => {
    call(`/api/plant/${plant}/connectors`).then((j) => { setList(j.connectors); setStore(j.store); setSel((s) => s ?? (j.connectors[0]?.id ?? "new")); }).catch((e) => setErr(e.message));
  }, [plant]);
  useEffect(() => { call("/api/connector-types").then((j) => setTypes(j.types)).catch((e) => setErr(e.message)); load(); }, [load]);
  useEffect(() => { const k = (e: KeyboardEvent) => e.key === "Escape" && onClose(); addEventListener("keydown", k); return () => removeEventListener("keydown", k); }, [onClose]);
  const cur = list.find((c) => c.id === sel);
  return (
    <div className="fixed inset-0 z-[60] flex items-center justify-center bg-slate-950/70 p-3 backdrop-blur-sm" role="dialog" aria-modal="true" aria-label="Connections">
      <div className="flex max-h-[92dvh] w-[min(1120px,100%)] flex-col overflow-hidden rounded-2xl border border-slate-700 bg-slate-950 text-slate-100 shadow-2xl">
        <header className="flex items-start justify-between gap-3 border-b border-slate-800 px-5 py-3">
          <div>
            <h2 className="text-lg font-semibold">Connections</h2>
            <p className="text-[12px] text-slate-400">Your plant&apos;s systems, reached directly: ServiceNow, SAP, databases, OPC UA servers and APIs. Credentials are encrypted and never shown again. Pulled data lands in {STORE[storeName] ?? "the raw store"}, as received.</p>
          </div>
          <button type="button" onClick={onClose} aria-label="Close" className="rounded-md border border-slate-700 px-2.5 py-1 text-slate-300 hover:text-white">×</button>
        </header>
        <div className="grid min-h-0 flex-1 md:grid-cols-[240px_1fr]">
          <nav className="twin-scroll overflow-y-auto border-b border-slate-800 p-3 md:border-b-0 md:border-r">
            <button type="button" onClick={() => setSel("new")} className={`mb-2 w-full rounded-lg border px-3 py-2 text-left text-[13px] font-semibold ${sel === "new" ? "border-sky-400 bg-sky-500/10" : "border-dashed border-slate-600 hover:border-slate-400"}`}>+ Add a connection</button>
            {list.map((c) => (
              <button key={c.id} type="button" onClick={() => setSel(c.id)} className={`mb-1.5 w-full rounded-lg border px-3 py-2 text-left ${sel === c.id ? "border-sky-400 bg-sky-500/10" : "border-slate-800 bg-slate-900/60 hover:border-slate-600"}`}>
                <p className="flex items-center gap-1.5 text-[13px] font-semibold"><Dot ok={c.last_test?.ok} />{c.name}</p>
                <p className="text-[11.5px] text-slate-500">{c.type_label}</p>
              </button>
            ))}
            <button type="button" onClick={() => setSel("raw")} className={`mt-2 w-full rounded-lg border px-3 py-2 text-left text-[13px] font-semibold ${sel === "raw" ? "border-sky-400 bg-sky-500/10" : "border-slate-800 hover:border-slate-600"}`}>Pulled data</button>
          </nav>
          <div className="twin-scroll min-h-0 overflow-y-auto px-5 py-4">
            {err && <p className="mb-3 rounded border border-red-700/60 bg-red-500/10 px-3 py-2 text-sm text-red-200">{err}</p>}
            {sel === "new" && <AddForm plant={plant} types={types} onSaved={(id) => { load(); setSel(id); }} />}
            {sel === "raw" && <Raw plant={plant} />}
            {cur && <Detail key={cur.id} plant={plant} c={cur} onChange={load} onDeleted={() => { setSel("new"); load(); }} />}
          </div>
        </div>
      </div>
    </div>
  );
}

const Dot = ({ ok }: { ok?: boolean }) => <span className={`inline-block h-2 w-2 shrink-0 rounded-full ${ok === true ? "bg-emerald-400" : ok === false ? "bg-red-400" : "bg-slate-500"}`} aria-label={ok === true ? "last test passed" : ok === false ? "last test failed" : "not tested"} />;

function AddForm({ plant, types, onSaved }: { plant: string; types: J[]; onSaved: (id: string) => void }) {
  const [t, setT] = useState<string>("servicenow");
  const [name, setName] = useState("");
  const [vals, setVals] = useState<Record<string, string>>({});
  const [res, setRes] = useState<J | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const type = types.find((x) => x.type === t);
  const pick = (k: string) => { setT(k); setVals({}); setRes(null); setName(""); };
  const preset = (p: J) => { setVals({ ...p.values }); setName(p.name); setRes({ ok: null, message: p.help ?? "" }); };
  const visible = (f: J) => !f.show_if || Object.entries(f.show_if).every(([k, v]) => (vals[k] ?? type?.fields.find((x: J) => x.name === k)?.default) === v);
  const values = () => { const out: Record<string, string> = {}; for (const f of type?.fields ?? []) { const v = vals[f.name] ?? f.default; if (v !== undefined && visible(f)) out[f.name] = v; } return out; };
  const go = async (what: "test" | "save") => {
    setBusy(what); setRes(null);
    try {
      if (what === "test") { const j = await call(`/api/plant/${plant}/connectors/test`, { method: "POST", body: JSON.stringify({ type: t, values: values() }) }); setRes({ ok: true, message: `${j.message} (${j.latency_ms} ms)` }); }
      else { const j = await call(`/api/plant/${plant}/connectors`, { method: "POST", body: JSON.stringify({ type: t, name, values: values() }) }); onSaved(j.id); }
    } catch (e) { setRes({ ok: false, message: (e as Error).message }); }
    setBusy(null);
  };
  if (!type) return <p className="text-sm text-slate-400">Loading…</p>;
  return (
    <div>
      <div className="grid gap-2 sm:grid-cols-3 lg:grid-cols-5">
        {types.map((x) => (
          <button key={x.type} type="button" aria-pressed={t === x.type} onClick={() => pick(x.type)} className={`rounded-xl border p-2.5 text-left ${t === x.type ? "border-sky-400 bg-sky-500/10" : "border-slate-700 bg-slate-900 hover:border-slate-500"}`}>
            <p className="text-[13.5px] font-semibold">{x.label}</p>
          </button>
        ))}
      </div>
      <p className="mt-2 text-[12.5px] text-slate-400">{type.blurb}</p>
      {type.presets.length > 0 && (
        <div className="mt-2 flex flex-wrap gap-1.5"><span className="self-center text-[12px] text-slate-500">Start from:</span>
          {type.presets.map((p: J) => <button key={p.name} type="button" onClick={() => preset(p)} className="rounded-full border border-slate-700 px-2.5 py-1 text-[12px] text-slate-300 hover:border-sky-400">{p.name}</button>)}
        </div>
      )}
      <div className="mt-3 grid gap-3 sm:grid-cols-2">
        <label className="text-[12px] text-slate-400">Name for this connection<input value={name} onChange={(e) => setName(e.target.value)} placeholder={type.label} className={inp} /></label>
        {type.fields.filter(visible).map((f: J) => (
          <label key={f.name} className={`text-[12px] text-slate-400 ${f.multiline ? "sm:col-span-2" : ""}`}>{f.label}{f.required && " *"}
            {f.options ? (
              <select value={vals[f.name] ?? f.default ?? ""} onChange={(e) => setVals({ ...vals, [f.name]: e.target.value })} className={inp}>
                {Object.entries(f.options).map(([k, l]) => <option key={k} value={k}>{l as string}</option>)}</select>
            ) : f.multiline ? (
              <textarea value={vals[f.name] ?? ""} onChange={(e) => setVals({ ...vals, [f.name]: e.target.value })} placeholder={f.placeholder} rows={3} className={inp} />
            ) : (
              <input type={f.secret ? "password" : "text"} autoComplete={f.secret ? "new-password" : "off"} value={vals[f.name] ?? ""} onChange={(e) => setVals({ ...vals, [f.name]: e.target.value })} placeholder={f.placeholder} className={inp} />
            )}
          </label>
        ))}
      </div>
      <div className="mt-3 flex flex-wrap items-center gap-2">
        <button type="button" disabled={!!busy} onClick={() => go("test")} className={`${btn} border border-slate-600 text-slate-100`}>{busy === "test" ? "Testing…" : "Test connection"}</button>
        <button type="button" disabled={!!busy} onClick={() => go("save")} className={`${btn} bg-sky-500 text-slate-950`}>{busy === "save" ? "Saving…" : "Save"}</button>
        {t === "opcua" && <span className="text-[12px] text-slate-400">With Sign &amp; Encrypt, save first: you then download our client certificate for your server to trust.</span>}
      </div>
      {res?.message && <p className={`mt-3 rounded border px-3 py-2 text-[13px] ${res.ok === true ? "border-emerald-700/60 bg-emerald-500/10 text-emerald-100" : res.ok === false ? "border-red-700/60 bg-red-500/10 text-red-100" : "border-slate-700 bg-slate-900 text-slate-300"}`}>{res.message}</p>}
    </div>
  );
}

function Detail({ plant, c, onChange, onDeleted }: { plant: string; c: J; onChange: () => void; onDeleted: () => void }) {
  const [test, setTest] = useState<J | null>(c.last_test);
  const [items, setItems] = useState<J[] | null>(null);
  const [q, setQ] = useState("");
  const [picked, setPicked] = useState<string[]>([]);
  const [data, setData] = useState<J | null>(null);
  const [pulled, setPulled] = useState<J | null>(null);
  const [limit, setLimit] = useState("500");
  const [busy, setBusy] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const multi = c.type === "opcua";
  const run = async (what: string, fn: () => Promise<void>) => { setBusy(what); setErr(null); try { await fn(); } catch (e) { setErr((e as Error).message); } setBusy(null); };
  const item = picked.join(",");
  const shown = useMemo(() => (items ?? []).filter((i) => !q || `${i.label} ${i.id}`.toLowerCase().includes(q.toLowerCase())).slice(0, 300), [items, q]);
  return (
    <div>
      <div className="flex flex-wrap items-center gap-2">
        <h3 className="text-[16px] font-semibold">{c.name}</h3><span className="rounded-full bg-slate-800 px-2 py-0.5 text-[11.5px] text-slate-300">{c.type_label}</span>
        <span className="text-[12px] text-slate-500">added by {c.created_by}, {c.created_at}</span>
        <button type="button" onClick={async () => { if (window.confirm(`Delete ${c.name}? Its saved credentials are removed.`)) { await call(`/api/plant/${plant}/connectors/${c.id}`, { method: "DELETE" }).catch(() => undefined); onDeleted(); } }}
          className="ml-auto rounded border border-slate-700 px-2 py-0.5 text-[12px] text-slate-300 hover:border-red-400">Delete</button>
      </div>
      <p className="mt-1 text-[12px] text-slate-400">{Object.entries(c.values).filter(([, v]) => v).map(([k, v]) => `${k}: ${v}`).join(" · ")}</p>
      {c.client_cert && c.values.security === "basic256sha256" && (
        <p className="mt-2 rounded border border-slate-700 bg-slate-900 px-3 py-2 text-[12.5px] text-slate-300">Client certificate for Sign &amp; Encrypt: <a href={`/api/plant/${plant}/connectors/${c.id}/client-cert`} className="font-semibold text-sky-300 underline">download it</a> and trust it on the OPC UA server (Ignition: Config → OPC UA → Security → Trusted; Kepware: OPC UA Configuration Manager → Trusted Clients).</p>
      )}
      <div className="mt-3 flex flex-wrap gap-2">
        <button type="button" disabled={!!busy} onClick={() => run("test", async () => { const j = await call(`/api/plant/${plant}/connectors/${c.id}/test`, { method: "POST" }); setTest(j); onChange(); })} className={`${btn} border border-slate-600 text-slate-100`}>{busy === "test" ? "Testing…" : "Test"}</button>
        <button type="button" disabled={!!busy} onClick={() => run("browse", async () => { const j = await call(`/api/plant/${plant}/connectors/${c.id}/browse`); setItems(j.items); })} className={`${btn} bg-sky-500 text-slate-950`}>{busy === "browse" ? "Browsing…" : "Browse"}</button>
      </div>
      {test && <p className={`mt-2 text-[12.5px] ${test.ok ? "text-emerald-300" : "text-red-300"}`}>{test.ok ? "Connected" : "Failed"}: {test.message}{test.latency_ms ? ` (${test.latency_ms} ms)` : ""}{test.at ? ` · ${String(test.at).replace("T", " ")} UTC` : ""}</p>}
      {err && <p className="mt-2 rounded border border-red-700/60 bg-red-500/10 px-3 py-2 text-[13px] text-red-100">{err}</p>}
      {items && (
        <div className="mt-3 grid gap-3 lg:grid-cols-[300px_1fr]">
          <div>
            <input value={q} onChange={(e) => setQ(e.target.value)} placeholder={`Filter ${items.length} ${multi ? "tags" : "items"}…`} aria-label="Filter" className={inp} />
            <ul className="twin-scroll mt-2 max-h-[46dvh] overflow-y-auto rounded-lg border border-slate-800">
              {shown.map((i) => {
                const on = picked.includes(i.id);
                return (
                  <li key={i.id}><button type="button" onClick={() => setPicked(multi ? (on ? picked.filter((x) => x !== i.id) : [...picked, i.id].slice(0, 50)) : [i.id])}
                    className={`w-full border-b border-slate-800 px-2.5 py-1.5 text-left text-[12.5px] ${on ? "bg-sky-500/15 text-white" : "text-slate-300 hover:bg-slate-900"}`}>
                    {i.label}<span className="block text-[11px] text-slate-500">{i.detail}{i.id !== i.label ? ` · ${i.id}` : ""}</span></button></li>);
              })}
            </ul>
            {c.type === "servicenow" && <p className="mt-1 text-[11.5px] text-slate-500">Any other table: <input aria-label="Table name" placeholder="table name" onKeyDown={(e) => { if (e.key === "Enter") setPicked([(e.target as HTMLInputElement).value.trim()]); }} className="w-28 rounded border border-slate-700 bg-slate-950 px-1.5 py-0.5" /></p>}
          </div>
          <div>
            <div className="flex flex-wrap items-end gap-2">
              <p className="min-w-0 flex-1 truncate text-[12.5px] text-slate-400">{picked.length ? `Selected: ${picked.length > 1 ? `${picked.length} tags` : picked[0]}` : multi ? "Pick one tag (with history) or several (current values)." : "Pick one."}</p>
              <button type="button" disabled={!picked.length || !!busy} onClick={() => run("preview", async () => { setPulled(null); setData(await call(`/api/plant/${plant}/connectors/${c.id}/preview`, { method: "POST", body: JSON.stringify({ item, limit: 50 }) })); })} className={`${btn} border border-slate-600 text-slate-100`}>{busy === "preview" ? "Reading…" : "Preview"}</button>
              <label className="text-[12px] text-slate-400">Rows<input value={limit} onChange={(e) => setLimit(e.target.value)} inputMode="numeric" className="mt-1 block w-20 rounded border border-slate-700 bg-slate-950 px-2 py-1 text-[13px]" /></label>
              <button type="button" disabled={!picked.length || !!busy} onClick={() => run("pull", async () => { setPulled(await call(`/api/plant/${plant}/connectors/${c.id}/pull`, { method: "POST", body: JSON.stringify({ item, limit: Number(limit) || 500 }) })); })} className={`${btn} bg-emerald-500 text-slate-950`}>{busy === "pull" ? "Pulling…" : "Pull into the raw store"}</button>
            </div>
            {pulled && <p className="mt-2 rounded border border-emerald-700/60 bg-emerald-500/10 px-3 py-2 text-[12.5px] text-emerald-100">Stored {pulled.stored} rows as batch {pulled.batch} in {STORE[pulled.backend] ?? pulled.backend} ({pulled.latency_ms} ms to read).</p>}
            {data && <Rows data={data} note={`${data.count} rows read in ${data.latency_ms} ms`} />}
          </div>
        </div>
      )}
    </div>
  );
}

function Rows({ data, note }: { data: J; note: string }) {
  const cols: string[] = data.columns ?? Object.keys(data.rows?.[0] ?? {});
  const cell = (v: unknown) => (v === null || v === undefined ? "" : typeof v === "object" ? JSON.stringify(v) : String(v));
  return (
    <div className="mt-2">
      <p className="text-[12px] text-slate-500">{note}</p>
      <div className="twin-scroll mt-1 max-h-[44dvh] overflow-auto rounded-lg border border-slate-800">
        <table className="min-w-full text-left text-[12px]">
          <thead className="sticky top-0 bg-slate-900 text-slate-400"><tr>{cols.map((k) => <th key={k} className="whitespace-nowrap px-2 py-1.5 font-medium">{k}</th>)}</tr></thead>
          <tbody>{(data.rows ?? []).map((r: J, i: number) => <tr key={i} className="border-t border-slate-800">{cols.map((k) => <td key={k} className="max-w-[240px] truncate whitespace-nowrap px-2 py-1 text-slate-200" title={cell(r[k])}>{cell(r[k])}</td>)}</tr>)}</tbody>
        </table>
      </div>
    </div>
  );
}

function Raw({ plant }: { plant: string }) {
  const [b, setB] = useState<J | null>(null);
  const [rows, setRows] = useState<J | null>(null);
  useEffect(() => { call(`/api/plant/${plant}/raw`).then(setB).catch(() => setB({ batches: [] })); }, [plant]);
  if (!b) return <p className="text-sm text-slate-400">Loading…</p>;
  return (
    <div>
      <h3 className="text-[16px] font-semibold">Pulled data</h3>
      <p className="mt-1 text-[12.5px] text-slate-400">Every pull is kept as received, one document per row, in {STORE[b.store] ?? b.store}. Each batch keeps its connection, item and time, so an investigation can cite exactly what it read.</p>
      {b.batches.length === 0 ? <p className="mt-3 text-sm text-slate-500">Nothing pulled yet.</p> : (
        <ul className="mt-3 space-y-1.5">{b.batches.map((x: J) => (
          <li key={x.batch}><button type="button" onClick={() => call(`/api/plant/${plant}/raw/${x.batch}`).then((j) => setRows({ ...j, batch: x.batch }))}
            className="w-full rounded-lg border border-slate-800 bg-slate-900/60 px-3 py-2 text-left text-[12.5px] hover:border-slate-600">
            <span className="font-semibold text-slate-100">{x.batch}</span> · {x.rows} rows · {x.connector} · {x.item} · <span className="text-slate-500">{String(x.fetched_at).slice(0, 19).replace("T", " ")}</span></button></li>))}
        </ul>
      )}
      {rows && <Rows data={{ rows: rows.rows }} note={`First ${rows.rows.length} rows of ${rows.batch}`} />}
    </div>
  );
}
