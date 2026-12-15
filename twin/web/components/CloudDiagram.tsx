"use client";

// The cloud deployment as a clean zone diagram: plant zones on the left, the customer's cloud on the right.
// Data moves along the connectors; hovering a service shows what it does and its name in the other clouds.
import { useEffect, useRef, useState } from "react";
import { CLOUDS, type CloudId } from "@/lib/cloud";
import { CLOUD_BOX, FLOWS, H, W, ZONES, pick, type Flow, type Item, type Zone } from "@/lib/cloudzones";
import { CloudIcon } from "./CloudIcons";

const FLOW_COLOR = { sap: "#0284c7", plc: "#d97706", app: "#7c3aed", ai: "#db2777", ops: "#475569", sec: "#047857" };

function midpoint(pts: [number, number][]) {
  let best = 0, bi = 0;
  for (let i = 0; i < pts.length - 1; i++) {
    const l = Math.hypot(pts[i + 1][0] - pts[i][0], pts[i + 1][1] - pts[i][1]);
    if (l > best) { best = l; bi = i; }
  }
  const [a, b] = [pts[bi], pts[bi + 1]];
  return { x: (a[0] + b[0]) / 2, y: (a[1] + b[1]) / 2, vertical: a[0] === b[0] };
}

function Tile({ it, z, cloud, onPick, picked }: { it: Item; z: Zone; cloud: CloudId; onPick: (id: string) => void; picked: boolean }) {
  const below = z.y + z.h < 640;
  const others = CLOUDS.filter((c) => typeof it.name === "object");
  return (
    <div className="group relative">
      <button type="button" onClick={() => onPick(it.id)}
        className={`flex h-full w-full items-center gap-1.5 rounded-md border bg-white px-1.5 py-1 text-left transition hover:border-slate-400 hover:shadow-sm focus-visible:outline focus-visible:outline-2 focus-visible:outline-sky-500 ${picked ? "border-slate-900 shadow" : "border-slate-200"}`}>
        <span className="grid h-6 w-6 flex-none place-items-center"><CloudIcon k={pick(it.icon, cloud)} size={22} /></span>
        <span className="line-clamp-2 text-[11px] font-medium leading-[1.2] text-slate-800">{pick(it.name, cloud)}</span>
      </button>
      {/* shown on hover or keyboard focus only */}
      <div role="tooltip" className={`pointer-events-none invisible absolute left-1/2 z-50 w-[250px] -translate-x-1/2 rounded-lg border border-slate-200 bg-white p-3 text-left opacity-0 shadow-xl transition-opacity duration-150 group-hover:visible group-hover:opacity-100 group-focus-within:visible group-focus-within:opacity-100 ${below ? "top-full mt-1.5" : "bottom-full mb-1.5"}`}>
        <p className="flex items-center gap-2 text-[13px] font-semibold text-slate-900"><CloudIcon k={pick(it.icon, cloud)} size={20} />{pick(it.name, cloud)}</p>
        <p className="mt-1.5 text-[12px] leading-snug text-slate-600">{it.what}</p>
        {others.length > 0 && (
          <ul className="mt-2 space-y-1 border-t border-slate-100 pt-2">
            {others.map((c) => (
              <li key={c.id} className="flex items-center gap-1.5 text-[11px]"><CloudIcon k={pick(it.icon, c.id)} size={14} /><b className="w-[74px] font-semibold" style={{ color: c.color }}>{c.label}</b><span className="text-slate-600">{pick(it.name, c.id)}</span></li>
            ))}
          </ul>
        )}
      </div>
    </div>
  );
}

function ZoneBox({ z, cloud, lit, onPick, picked }: { z: Zone; cloud: CloudId; lit: boolean; onPick: (id: string) => void; picked: string | null }) {
  const rows = Math.ceil(z.items.length / z.cols);
  return (
    <section aria-label={z.title} style={{ left: z.x, top: z.y, width: z.w, height: z.h, borderColor: z.tone }}
      className={`absolute flex flex-col rounded-lg border-[1.5px] bg-[#fbfaf7] transition-opacity duration-300 hover:z-40 ${lit ? "opacity-100" : "opacity-30"}`}>
      <header className="flex items-baseline gap-2 px-2.5 pt-1.5">
        <h3 className="text-[11.5px] font-semibold uppercase tracking-[0.04em]" style={{ color: z.tone }}>{z.title}</h3>
        {z.note && <span className="truncate text-[10.5px] text-slate-500">{pick(z.note, cloud)}</span>}
      </header>
      <div className="grid min-h-0 flex-1 gap-1.5 p-2" style={{ gridTemplateColumns: `repeat(${z.cols}, minmax(0, 1fr))`, gridTemplateRows: `repeat(${rows}, minmax(0, 1fr))` }}>
        {z.items.map((it) => <Tile key={it.id} it={it} z={z} cloud={cloud} onPick={onPick} picked={picked === it.id} />)}
      </div>
    </section>
  );
}

function Flows({ lit }: { lit: Set<string> | null }) {
  return (
    <svg width={W} height={H} className="pointer-events-none absolute inset-0 z-30 overflow-visible" aria-hidden>
      <defs>
        {Object.entries(FLOW_COLOR).map(([k, c]) => (
          <marker key={k} id={`arr-${k}`} viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0 0 10 5 0 10z" fill={c} /></marker>
        ))}
      </defs>
      {FLOWS.map((f: Flow) => {
        const on = !lit || lit.has(f.id);
        return (
          <polyline key={f.id} points={f.pts.map((p) => p.join(",")).join(" ")} fill="none" stroke={FLOW_COLOR[f.kind]} strokeWidth={on ? 2.2 : 1.4}
            strokeOpacity={on ? 0.95 : 0.25} strokeDasharray={f.kind === "sec" ? "3 4" : "7 5"} markerEnd={`url(#arr-${f.kind})`} className={on ? "flow-dash" : ""} />
        );
      })}
    </svg>
  );
}

export default function CloudDiagram({ cloud, zones, flows, picked, onPick }: {
  cloud: CloudId; zones: Set<string> | null; flows: Set<string> | null; picked: string | null; onPick: (id: string) => void;
}) {
  const box = useRef<HTMLDivElement>(null);
  const [fit, setFit] = useState({ s: 1, x: 0, y: 0 });
  useEffect(() => {
    const el = box.current;
    if (!el) return;
    const ro = new ResizeObserver(() => {
      const r = el.getBoundingClientRect();
      const s = Math.min(r.width / W, r.height / H);
      setFit({ s, x: (r.width - W * s) / 2, y: (r.height - H * s) / 2 });
    });
    ro.observe(el);
    return () => ro.disconnect();
  }, []);
  const cl = CLOUDS.find((c) => c.id === cloud)!;
  return (
    <div ref={box} className="absolute inset-0">
      <div className="absolute left-0 top-0 origin-top-left" style={{ width: W, height: H, transform: `translate(${fit.x}px, ${fit.y}px) scale(${fit.s})` }}>
        {/* the customer's cloud account */}
        <div className="absolute rounded-xl border-2 border-dashed" style={{ left: CLOUD_BOX.x, top: CLOUD_BOX.y, width: CLOUD_BOX.w, height: CLOUD_BOX.h, borderColor: cl.color, background: `${cl.color}08` }}>
          <p className="absolute left-4 top-2 flex items-baseline gap-2 text-[15px] font-semibold" style={{ color: cl.color }}>
            {cl.label} <span className="text-[12.5px] font-normal text-slate-600">{cl.account}</span>
          </p>
        </div>
        {ZONES.map((z) => <ZoneBox key={z.id} z={z} cloud={cloud} lit={!zones || zones.has(z.id)} onPick={onPick} picked={picked} />)}
        <Flows lit={flows} />
        {FLOWS.map((f) => {
          const m = midpoint(f.pts), on = !flows || flows.has(f.id);
          if (!on || f.pts.length < 2) return null;
          const long = Math.hypot(f.pts[f.pts.length - 1][0] - f.pts[0][0], f.pts[f.pts.length - 1][1] - f.pts[0][1]) > 60;
          if (!long && !flows) return null; // short hops are labelled only during the tour
          return (
            <span key={f.id} className="pointer-events-none absolute z-30 -translate-x-1/2 -translate-y-1/2 whitespace-nowrap rounded-full border bg-white px-2 py-0.5 text-[10.5px] font-semibold shadow-sm"
              style={{ left: m.x, top: m.y, color: FLOW_COLOR[f.kind], borderColor: FLOW_COLOR[f.kind] }}>{f.label}</span>
          );
        })}
      </div>
    </div>
  );
}
