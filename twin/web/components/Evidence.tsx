"use client";
// Uploads and audit evidence for the open plant. Upload: warranty claims, failure analysis reports, photos of
// handwritten notes and camera frames, each kept with its fingerprint. Audit: ISO 9001 or IATF 16949 clauses
// checked against the plant's records, an 8D drafted from them, and a downloadable evidence pack.
import { useCallback, useEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import type { PlantId } from "@/lib/plants";

type Upload = { id: string; kind: string; filename: string; size: number; sha256: string; station: string; lot: string; uploaded_by: string; uploaded_at: string; status: string; summary: Record<string, unknown> & { message?: string } };
type Clause = { clause: string; ask: string; status: "found" | "partial" | "missing"; evidence: string; src: string };
type Audit = { standard: string; clauses: Clause[]; eight_d: { d: string; text: string; src: string }[]; counts: Record<string, number> };

const KINDS = [
  { id: "warranty", label: "Warranty claims", hint: "CSV or Excel export, or a photo or scan of claim forms", accept: ".csv,.tsv,.txt,.xlsx,.pdf,image/jpeg,image/png,image/webp", sample: "warranty" },
  { id: "report", label: "CAPA / 8D / failure report", hint: "PDF, scan or phone photo of a CAPA, 8D, lab or teardown report", accept: ".pdf,.txt,.md,image/jpeg,image/png,image/webp", sample: "report" },
  { id: "note", label: "Handwritten note", hint: "Phone photo of a shift log, rework tag or check sheet", accept: "image/jpeg,image/png,image/webp", sample: null },
  { id: "frame", label: "Camera frame", hint: "A frame from a line camera. For a live feed, connect the camera on the station", accept: "image/jpeg,image/png,image/webp", sample: null },
] as const;
const STATUS: Record<string, [string, string]> = {
  read: ["Read", "border-emerald-700/60 bg-emerald-500/10 text-emerald-200"],
  needs_review: ["Needs a person", "border-amber-700/60 bg-amber-500/10 text-amber-200"],
  needs_ocr: ["Needs OCR", "border-amber-700/60 bg-amber-500/10 text-amber-200"],
  error: ["Could not read", "border-red-700/60 bg-red-500/10 text-red-200"],
};
const CL: Record<Clause["status"], [string, string]> = {
  found: ["Evidence found", "bg-emerald-500/15 text-emerald-200"],
  partial: ["Partial", "bg-amber-500/15 text-amber-200"],
  missing: ["Missing", "bg-red-500/15 text-red-200"],
};
const btn = "rounded-md px-3 py-1.5 text-sm font-semibold focus-visible:outline focus-visible:outline-2 focus-visible:outline-sky-400 disabled:opacity-50";

export function EvidenceButton({ plant, stations }: { plant: PlantId; stations: { id: string; name: string }[] }) {
  const [open, setOpen] = useState(false);
  return (
    <>
      <button type="button" onClick={() => setOpen(true)} className="rounded px-2.5 py-1.5 text-[13px] font-semibold text-slate-200 bg-slate-800 hover:bg-slate-700 hover:text-white lg:px-2 lg:py-1 lg:text-xs focus-visible:outline focus-visible:outline-2 focus-visible:outline-sky-400">
        Uploads &amp; audit
      </button>
      {open && createPortal(<Panel plant={plant} stations={stations} onClose={() => setOpen(false)} />, document.body)}
    </>
  );
}

function Panel({ plant, stations, onClose }: { plant: PlantId; stations: { id: string; name: string }[]; onClose: () => void }) {
  const [tab, setTab] = useState<"upload" | "audit">("upload");
  useEffect(() => { const k = (e: KeyboardEvent) => e.key === "Escape" && onClose(); addEventListener("keydown", k); return () => removeEventListener("keydown", k); }, [onClose]);
  return (
    <div className="fixed inset-0 z-[60] flex items-center justify-center bg-slate-950/70 p-3 backdrop-blur-sm" role="dialog" aria-modal="true" aria-label="Uploads and audit evidence">
      <div className="flex max-h-[90dvh] w-[min(980px,100%)] flex-col overflow-hidden rounded-2xl border border-slate-700 bg-slate-950 text-slate-100 shadow-2xl">
        <header className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-800 px-5 py-3">
          <h2 className="text-lg font-semibold">Uploads and audit evidence</h2>
          <div className="flex items-center gap-2">
            <div className="flex rounded-lg bg-slate-900 p-0.5" role="tablist">
              {([["upload", "Upload data"], ["audit", "Audit evidence"]] as const).map(([id, l]) => (
                <button key={id} type="button" role="tab" aria-selected={tab === id} onClick={() => setTab(id)}
                  className={`rounded-md px-3 py-1 text-[13px] font-semibold ${tab === id ? "bg-slate-700 text-white" : "text-slate-400 hover:text-slate-200"}`}>{l}</button>
              ))}
            </div>
            <button type="button" onClick={onClose} aria-label="Close" className="rounded-md border border-slate-700 px-2.5 py-1 text-slate-300 hover:text-white">×</button>
          </div>
        </header>
        <div className="twin-scroll min-h-0 flex-1 overflow-y-auto px-5 py-4">
          {tab === "upload" ? <UploadTab plant={plant} stations={stations} /> : <AuditTab plant={plant} />}
        </div>
      </div>
    </div>
  );
}

function UploadTab({ plant, stations }: { plant: PlantId; stations: { id: string; name: string }[] }) {
  const [kind, setKind] = useState<string>("warranty");
  const [station, setStation] = useState("");
  const [lot, setLot] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [list, setList] = useState<Upload[]>([]);
  const [vision, setVision] = useState(false);
  const input = useRef<HTMLInputElement>(null);
  const k = KINDS.find((x) => x.id === kind)!;

  const load = useCallback(() => {
    fetch(`/api/plant/${plant}/uploads`, { credentials: "same-origin" }).then((r) => r.json()).then((j) => { setList(j.uploads); setVision(j.vision); }).catch(() => setErr("Could not load the uploads."));
  }, [plant]);
  useEffect(() => { load(); }, [load]);

  const send = async (file: File) => {
    setBusy(true); setErr(null);
    const fd = new FormData();
    fd.append("kind", kind); fd.append("file", file); fd.append("station", station); fd.append("lot", lot);
    try {
      const r = await fetch(`/api/plant/${plant}/uploads`, { method: "POST", body: fd, credentials: "same-origin" });
      if (!r.ok) setErr((await r.json().catch(() => null))?.detail ?? `Upload failed (${r.status}).`);
      load();
    } catch { setErr("Upload failed. Check the connection and try again."); }
    setBusy(false);
    if (input.current) input.current.value = "";
  };
  const trySample = async () => {
    if (!k.sample) return;
    const r = await fetch(`/api/plant/${plant}/samples/${k.sample}`, { credentials: "same-origin" });
    const blob = await r.blob();
    await send(new File([blob], k.sample === "warranty" ? `${plant}-warranty-sample.csv` : `${plant}-8D-sample.txt`, { type: blob.type }));
  };

  return (
    <div>
      <div className="grid gap-2 sm:grid-cols-4">
        {KINDS.map((x) => (
          <button key={x.id} type="button" onClick={() => setKind(x.id)} aria-pressed={kind === x.id}
            className={`rounded-xl border p-3 text-left ${kind === x.id ? "border-sky-400 bg-sky-500/10" : "border-slate-700 bg-slate-900 hover:border-slate-500"}`}>
            <p className="text-[14px] font-semibold">{x.label}</p>
            <p className="mt-1 text-[12px] leading-snug text-slate-400">{x.hint}</p>
          </button>
        ))}
      </div>
      <div className="mt-3 flex flex-wrap items-end gap-2 rounded-xl border border-slate-800 bg-slate-900/60 p-3">
        {(kind === "note" || kind === "frame") && (
          <>
            <label className="text-[12px] text-slate-400">Station
              <select value={station} onChange={(e) => setStation(e.target.value)} className="mt-1 block rounded border border-slate-700 bg-slate-950 px-2 py-1.5 text-[13px] text-slate-100">
                <option value="">Not known</option>
                {stations.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
              </select>
            </label>
            <label className="text-[12px] text-slate-400">Batch or lot
              <input value={lot} onChange={(e) => setLot(e.target.value)} placeholder="optional" className="mt-1 block w-28 rounded border border-slate-700 bg-slate-950 px-2 py-1.5 text-[13px] text-slate-100" />
            </label>
          </>
        )}
        <input ref={input} type="file" accept={k.accept} className="hidden" onChange={(e) => { const f = e.target.files?.[0]; if (f) send(f); }} />
        <button type="button" disabled={busy} onClick={() => input.current?.click()} className={`${btn} bg-sky-500 text-slate-950`}>{busy ? "Reading…" : `Choose ${k.label.toLowerCase()}`}</button>
        {k.sample && <button type="button" disabled={busy} onClick={trySample} className={`${btn} border border-slate-700 text-slate-200`}>Try a sample file</button>}
        <p className="basis-full text-[12px] text-slate-500">
          Up to 8 MB. Kept as received, with a SHA-256 fingerprint, who sent it and when.
          {vision ? " Photos and scans are read by the vision model; a person confirms anything below 80% confidence and every defect call."
                  : " Photos and scans are stored but not read: the vision model is not connected here, so a person reviews them."}
        </p>
      </div>
      {err && <p className="mt-3 rounded border border-red-700/60 bg-red-500/10 px-3 py-2 text-sm text-red-200">{err}</p>}
      <h3 className="mt-4 text-[13px] font-semibold text-slate-300">Uploaded for this plant</h3>
      {list.length === 0 ? <p className="mt-1 text-sm text-slate-500">Nothing yet. Try a sample warranty file to see how it is read.</p> : (
        <ul className="mt-2 space-y-2">
          {list.map((u) => {
            const st = STATUS[u.status] ?? [u.status, "border-slate-700 text-slate-300"];
            const s = u.summary as Record<string, unknown>;
            return (
              <li key={u.id} className="rounded-lg border border-slate-800 bg-slate-900/60 px-3 py-2">
                <div className="flex flex-wrap items-center gap-2">
                  <span className={`rounded-full border px-2 py-0.5 text-[11px] font-semibold ${st[1]}`}>{st[0]}</span>
                  <a href={`/api/plant/${plant}/uploads/${u.id}/file`} target="_blank" rel="noreferrer" className="font-medium text-slate-100 underline decoration-slate-600 underline-offset-2">{u.filename}</a>
                  <span className="text-[12px] text-slate-500">{KINDS.find((x) => x.id === u.kind)?.label} · {(u.size / 1024).toFixed(0)} KB · {u.uploaded_by} · {String(u.uploaded_at).slice(0, 16).replace("T", " ")}</span>
                </div>
                {u.summary.message && <p className="mt-1 text-[13px] text-slate-300">{u.summary.message}</p>}
                {Array.isArray(s.failure_modes) && (s.failure_modes as [string, number][]).length > 0 && (
                  <p className="mt-1 text-[12px] text-slate-400">Failure modes: {(s.failure_modes as [string, number][]).map(([m, n]) => `${m} (${n})`).join(" · ")}</p>
                )}
                {Boolean(s.fields) && Object.keys(s.fields as object).length > 0 && (
                  <p className="mt-1 text-[12px] text-slate-400">{Object.entries(s.fields as Record<string, string>).map(([kk, v]) => `${kk}: ${v || "–"}`).join(" · ")}</p>
                )}
                <p className="mt-1 break-all font-mono text-[10.5px] text-slate-500">SHA-256 {u.sha256}</p>
              </li>
            );
          })}
        </ul>
      )}
    </div>
  );
}

function AuditTab({ plant }: { plant: PlantId }) {
  const [std, setStd] = useState<"iatf" | "iso9001">("iatf");
  const [a, setA] = useState<Audit | null>(null);
  const [err, setErr] = useState<string | null>(null);
  useEffect(() => {
    let live = true;
    fetch(`/api/plant/${plant}/audit?std=${std}`, { credentials: "same-origin" }).then((r) => r.json()).then((j) => { if (live) { setA(j); setErr(null); } }).catch(() => live && setErr("Could not build the audit view."));
    return () => { live = false; };
  }, [plant, std]);
  return (
    <div>
      <div className="flex flex-wrap items-center gap-2">
        <div className="flex rounded-lg bg-slate-900 p-0.5">
          {([["iatf", "IATF 16949"], ["iso9001", "ISO 9001"]] as const).map(([id, l]) => (
            <button key={id} type="button" aria-pressed={std === id} onClick={() => { setA(null); setStd(id); }}
              className={`rounded-md px-3 py-1 text-[13px] font-semibold ${std === id ? "bg-slate-700 text-white" : "text-slate-400 hover:text-slate-200"}`}>{l}</button>
          ))}
        </div>
        {a && <p className="text-[12.5px] text-slate-400">{a.counts.found ?? 0} found · {a.counts.partial ?? 0} partial · {a.counts.missing ?? 0} missing</p>}
        <div className="ml-auto flex gap-2">
          <a href={`/api/plant/${plant}/audit/report?std=${std}`} target="_blank" rel="noreferrer" className={`${btn} border border-slate-700 text-slate-200`}>Open report</a>
          <a href={`/api/plant/${plant}/audit/pack?std=${std}`} className={`${btn} bg-emerald-500 text-slate-950`}>Download evidence pack (.zip)</a>
        </div>
      </div>
      <p className="mt-2 text-[12.5px] text-slate-500">Each clause is checked against this plant&apos;s records and uploads. The pack holds a printable report, the records as CSV, the original uploads and a SHA-256 manifest. Simulated data.</p>
      {err && <p className="mt-3 rounded border border-red-700/60 bg-red-500/10 px-3 py-2 text-sm text-red-200">{err}</p>}
      {!a && !err && <p className="mt-3 text-sm text-slate-400">Checking the records…</p>}
      {a && (
        <>
          <div className="twin-scroll mt-3 overflow-x-auto rounded-lg border border-slate-800">
            <table className="w-full min-w-[720px] text-left text-[12.5px]">
              <thead className="bg-slate-900 text-slate-400"><tr><th className="px-3 py-2 font-medium">Clause</th><th className="px-3 py-2 font-medium">Status</th><th className="px-3 py-2 font-medium">Evidence</th></tr></thead>
              <tbody>{a.clauses.map((c) => (
                <tr key={c.clause} className="border-t border-slate-800 align-top">
                  <td className="w-[30%] px-3 py-2"><p className="font-semibold text-slate-100">{c.clause}</p><p className="text-[12px] text-slate-500">{c.ask}</p></td>
                  <td className="px-3 py-2"><span className={`whitespace-nowrap rounded-full px-2 py-0.5 text-[11px] font-semibold ${CL[c.status][1]}`}>{CL[c.status][0]}</span></td>
                  <td className="px-3 py-2 text-slate-200">{c.evidence}<p className="mt-0.5 text-[11.5px] text-slate-500">Source: {c.src}</p></td>
                </tr>
              ))}</tbody>
            </table>
          </div>
          <h3 className="mt-4 text-[13px] font-semibold text-slate-300">8D drafted from the records</h3>
          <ol className="mt-2 space-y-1.5">
            {a.eight_d.map((d) => (
              <li key={d.d} className="rounded-lg border border-slate-800 bg-slate-900/60 px-3 py-2 text-[13px]">
                <span className="font-semibold text-slate-100">{d.d}</span><span className="text-slate-300">: {d.text}</span>
                <p className="text-[11.5px] text-slate-500">Source: {d.src}</p>
              </li>
            ))}
          </ol>
        </>
      )}
    </div>
  );
}
