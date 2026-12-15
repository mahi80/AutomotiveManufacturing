"use client";
// Infra requirements as a table: one row per need, the service in each cloud, and a first sizing.
import { useMemo, useState } from "react";
import { INFRA, TOTALS } from "@/lib/infra";
import { CLOUDS, type CloudId } from "@/lib/cloud";

const LAYERS = Array.from(new Set(INFRA.map((r) => r.layer)));

export default function InfraTable({ cloud }: { cloud: CloudId }) {
  const [layer, setLayer] = useState<string>("All");
  const rows = useMemo(() => INFRA.filter((r) => layer === "All" || r.layer === layer), [layer]);

  const csv = () => {
    const head = ["Layer", "Need", "Azure", "AWS", "GCP", "Pilot (1 plant)", "Production (5 plants)", "Why"];
    const esc = (v: string) => `"${v.replace(/"/g, '""')}"`;
    const body = INFRA.map((r) => [r.layer, r.need, r.azure, r.aws, r.gcp, r.pilot, r.prod, r.why].map(esc).join(","));
    const url = URL.createObjectURL(new Blob([[head.join(","), ...body].join("\n")], { type: "text/csv" }));
    const a = document.createElement("a"); a.href = url; a.download = "infra-requirements.csv"; a.click(); URL.revokeObjectURL(url);
  };

  return (
    <div className="flex h-full flex-col overflow-hidden rounded-xl border border-slate-300 bg-white shadow-sm">
      <div className="flex flex-wrap items-center gap-2 border-b border-slate-200 px-4 py-3">
        <div className="mr-auto">
          <h2 className="text-base font-semibold text-slate-900">Infra requirements</h2>
          <p className="text-[12.5px] text-slate-500">Each need, the service in each cloud, and a first sizing. Sizes are estimates to confirm in the pilot.</p>
        </div>
        <label className="text-[12.5px] text-slate-600">Layer{" "}
          <select value={layer} onChange={(e) => setLayer(e.target.value)} className="ml-1 rounded border border-slate-300 bg-white px-2 py-1 text-[12.5px]">
            {["All", ...LAYERS].map((l) => <option key={l}>{l}</option>)}
          </select>
        </label>
        <button type="button" onClick={csv} className="rounded border border-slate-300 bg-white px-3 py-1 text-[12.5px] font-semibold text-slate-700 hover:bg-slate-50">Download CSV</button>
      </div>
      <div className="twin-scroll min-h-0 flex-1 overflow-auto">
        <table className="w-full min-w-[1180px] border-collapse text-left text-[12.5px] leading-snug">
          <thead className="sticky top-0 z-10 bg-slate-50 text-slate-600">
            <tr>
              <th className="px-3 py-2 font-semibold">Layer</th>
              <th className="px-3 py-2 font-semibold">Need</th>
              {CLOUDS.map((c) => (
                <th key={c.id} className="px-3 py-2 font-semibold" style={cloud === c.id ? { color: "#fff", background: c.color } : { color: c.color }}>{c.label}</th>
              ))}
              <th className="px-3 py-2 font-semibold">Pilot (1 plant)</th>
              <th className="px-3 py-2 font-semibold">Production (5 plants)</th>
              <th className="px-3 py-2 font-semibold">Why</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((r, i) => (
              <tr key={r.need} className={`border-t border-slate-100 align-top ${i % 2 ? "bg-slate-50/50" : ""}`}>
                <td className="whitespace-nowrap px-3 py-2 font-semibold text-slate-500">{r.layer}</td>
                <td className="px-3 py-2 font-semibold text-slate-900">{r.need}</td>
                {CLOUDS.map((c) => (
                  <td key={c.id} className="px-3 py-2 text-slate-700" style={cloud === c.id ? { background: `${c.color}14`, boxShadow: `inset 3px 0 0 ${c.color}` } : undefined}>{r[c.id]}</td>
                ))}
                <td className="px-3 py-2 tabular-nums text-slate-700">{r.pilot}</td>
                <td className="px-3 py-2 tabular-nums text-slate-700">{r.prod}</td>
                <td className="px-3 py-2 text-slate-500">{r.why}</td>
              </tr>
            ))}
          </tbody>
          <tfoot>
            <tr className="border-t-2 border-slate-300 bg-slate-50 font-semibold text-slate-900">
              <td className="px-3 py-2" colSpan={5}>Total, approximate</td>
              <td className="px-3 py-2">{TOTALS.pilot}</td>
              <td className="px-3 py-2">{TOTALS.prod}</td>
              <td className="px-3 py-2 font-normal text-slate-500">Plus model tokens, billed per use</td>
            </tr>
          </tfoot>
        </table>
      </div>
    </div>
  );
}
