"use client";

import { useEffect, useRef, useState, type ReactNode } from "react";
import {
  LEVEL_COLOR, levelFor, modeLabel, modesFor, rpn, tagLine,
  type AgentStep, type Moment, type Note, type Plant, type Snapshot, type Table, type Trend, type VisionSample,
} from "@/lib/plants";
import { useClaim, usePlant, useTwin, type Fx } from "@/lib/store";
import { ChatDock, FeedPanel, IssuePopup } from "./Live";
import { go } from "@/lib/nav";
import Account from "./Account";
import Maya from "./Maya";
import { RaiseServiceNow, StationData } from "./Connect";
import { EvidenceButton } from "./Evidence";
import { EngineeringButton } from "./Engineering";
import { ConnectionsButton } from "./Connections";
import { CasesButton, saveRunAsCase } from "./Cases";

/* ---------- small pieces ---------- */

const Eyebrow = ({ children }: { children: ReactNode }) => (
  <p className="text-[11px] font-semibold uppercase tracking-[0.14em] text-sky-400">{children}</p>
);
const H2 = ({ children }: { children: ReactNode }) => (
  <h2 className="mt-0.5 text-lg font-semibold leading-snug tracking-tight text-slate-50">{children}</h2>
);
const H3 = ({ children }: { children: ReactNode }) => (
  <h3 className="mt-4 text-[13px] font-semibold text-slate-200">{children}</h3>
);
const P = ({ children }: { children: ReactNode }) => (
  <p className="mt-1.5 text-sm leading-relaxed text-slate-300">{children}</p>
);

function Callout({ tone, children }: { tone: "warn" | "bad" | "info"; children: ReactNode }) {
  const c = {
    warn: "border-amber-500 bg-amber-500/10 text-amber-100",
    bad: "border-red-500 bg-red-500/10 text-red-100",
    info: "border-sky-500 bg-sky-500/10 text-sky-100",
  }[tone];
  return <div className={`mt-3 border-l-2 px-3 py-2 text-sm leading-relaxed ${c}`}>{children}</div>;
}

const Notes = ({ notes }: { notes: Note[] }) => <>{notes.map((n) => <Callout key={n.text} tone={n.tone}>{n.text}</Callout>)}</>;

function Dot({ color }: { color: string }) {
  return <span className="inline-block h-2.5 w-2.5 shrink-0 rounded-full" style={{ background: color }} aria-hidden />;
}

function DataTable({ t }: { t: Table }) {
  const flagged = (i: number, j: number) => j === t.badCol || (t.bad ?? []).some(([r, c]) => r === i && c === j);
  return (
    <div className="mt-2 overflow-x-auto">
      <table className="w-full border-collapse text-left text-[13px] tabular-nums">
        <thead>
          <tr>{t.cols.map((c) => <th key={c} className="border-b border-slate-700 py-1.5 pr-3 font-medium text-slate-400">{c}</th>)}</tr>
        </thead>
        <tbody>
          {t.rows.map((r, i) => (
            <tr key={i}>
              {r.map((v, j) => (
                <td key={j} className={`border-b border-slate-800 py-1.5 pr-3 align-top ${flagged(i, j) ? "font-semibold text-red-400" : "text-slate-200"}`}>{v}</td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

const DIGITS: Record<string, number> = { "%": 1, hours: 1, alarms: 0, HRC: 0, g: 1, "µm": 1 };
const short = (v: number, unit: string) => (Math.abs(v) >= 100 ? Math.round(v).toLocaleString("en-IN") : String(Number(v.toFixed(DIGITS[unit] ?? 2))));

/** A small run chart: one point a lot, with the limit drawn as a dashed line. */
function TrendChart({ t }: { t: Trend }) {
  const W = 360, H = 108, L = 6, R = 6, T = 14, B = 18;
  const limits = [t.lo, t.hi].filter((v): v is number => v !== null);
  const ys = t.points.map((p) => p.y);
  let min = Math.min(...ys, ...limits), max = Math.max(...ys, ...limits);
  const pad = (max - min || 1) * 0.14;
  min -= pad; max += pad;
  const X = (i: number) => L + (i * (W - L - R)) / Math.max(1, t.points.length - 1);
  const Y = (v: number) => T + (1 - (v - min) / (max - min)) * (H - T - B);
  const first = t.points[0], last = t.points[t.points.length - 1];
  const out = t.points.filter((p) => p.bad).length;
  return (
    <svg viewBox={`0 0 ${W} ${H}`} className="mt-2 w-full" role="img"
      aria-label={`${t.title}, ${t.points.length} readings from ${first.x} to ${last.x}. Latest ${short(last.y, t.unit)} ${t.unit}. ${out} outside the limit.`}>
      {limits.map((v) => (
        <g key={v}>
          <line x1={L} x2={W - R} y1={Y(v)} y2={Y(v)} stroke="#ef4444" strokeWidth="1" strokeDasharray="4 3" />
          <text x={W - R} y={Y(v) - 3} textAnchor="end" fontSize="10" fill="#fca5a5">limit {short(v, t.unit)}</text>
        </g>
      ))}
      <polyline points={t.points.map((p, i) => `${X(i).toFixed(1)},${Y(p.y).toFixed(1)}`).join(" ")} fill="none" stroke="#64748b" strokeWidth="1.5" />
      {t.points.map((p, i) => <circle key={p.x} cx={X(i)} cy={Y(p.y)} r={p.bad ? 3.6 : 2.6} fill={p.bad ? "#ef4444" : "#38bdf8"} />)}
      <text x={L} y={H - 4} fontSize="10" fill="#94a3b8">{first.x}</text>
      <text x={W - R} y={H - 4} textAnchor="end" fontSize="10" fill="#94a3b8">{last.x} · {short(last.y, t.unit)} {t.unit}</text>
    </svg>
  );
}

const pill = (on: boolean) =>
  `shrink-0 rounded-full border px-3 py-1.5 text-[13px] font-medium transition-colors focus-visible:outline focus-visible:outline-2 focus-visible:outline-sky-400 ${
    on ? "border-sky-400 bg-sky-400 text-slate-950" : "border-slate-600 bg-slate-950/80 text-slate-200 hover:border-slate-400"
  }`;
const ghost = "rounded-md border border-slate-600 px-3 py-2 text-sm font-medium text-slate-100 hover:border-slate-400 focus-visible:outline focus-visible:outline-2 focus-visible:outline-sky-400";

/* ---------- top bar ---------- */

/** Desktop: the three moments of the story side by side. */
function MomentTabs() {
  const plant = usePlant();
  const moment = useTwin((s) => s.moment);
  const setMoment = useTwin((s) => s.setMoment);
  return (
    <div className="pointer-events-auto flex rounded-lg border border-slate-700 bg-slate-950/80 p-1 backdrop-blur" role="group" aria-label="Moment in the story">
      {plant.data.moments.map((m, i) => (
        <button
          key={m.name} type="button" onClick={() => setMoment(i as Moment)} aria-pressed={i === moment}
          className={`rounded-md px-3 py-1.5 text-[13px] font-medium focus-visible:outline focus-visible:outline-2 focus-visible:outline-sky-400 ${i === moment ? "bg-slate-200 text-slate-950" : "text-slate-300 hover:text-white"}`}
        >
          {m.name}
        </button>
      ))}
    </div>
  );
}

/** Phone: one moment at a time, with a button each way. */
function MomentStepper() {
  const plant = usePlant();
  const moment = useTwin((s) => s.moment);
  const setMoment = useTwin((s) => s.setMoment);
  const arrow = "px-3 py-2 text-lg leading-none text-slate-200 disabled:opacity-30 focus-visible:outline focus-visible:outline-2 focus-visible:outline-sky-400";
  return (
    <div className="flex shrink-0 items-center rounded-md bg-slate-800/70 lg:hidden" role="group" aria-label="Moment in the story">
      <button type="button" className={arrow} disabled={moment === 0} onClick={() => setMoment((moment - 1) as Moment)} aria-label="Earlier moment">‹</button>
      <span className="w-24 text-center text-xs font-medium leading-tight text-slate-100" aria-live="polite">{plant.data.moments[moment].name}</span>
      <button type="button" className={arrow} disabled={moment === 2} onClick={() => setMoment((moment + 1) as Moment)} aria-label="Later moment">›</button>
    </div>
  );
}

function ModePills({ className }: { className: string }) {
  const plant = usePlant();
  const mode = useTwin((s) => s.mode);
  const setMode = useTwin((s) => s.setMode);
  return (
    <nav className={className} aria-label="Views">
      {modesFor(plant).map((m) => (
        <button key={m.id} type="button" onClick={() => setMode(m.id)} aria-pressed={m.id === mode} className={pill(m.id === mode)}>{modeLabel(plant, m)}</button>
      ))}
    </nav>
  );
}

function TopBar() {
  const plant = usePlant();
  const moment = useTwin((s) => s.moment);
  return (
    <header className="pointer-events-none absolute inset-x-0 top-0 z-30 flex items-start justify-between gap-3 p-3 lg:p-4">
      {/* on a phone this box is the whole bar: the plant switch stands in for the title, and the moment stepper shares the clock's row */}
      <div className="pointer-events-auto flex w-full flex-col rounded-lg border border-slate-700 border-l-[3px] border-l-amber-400 bg-slate-950/90 px-3 py-2 backdrop-blur lg:w-auto">
        <h1 className="sr-only lg:not-sr-only lg:text-xl lg:font-semibold lg:leading-tight lg:tracking-tight lg:text-slate-50">{plant.data.name}</h1>
        <div className="mt-1.5 flex items-center justify-between gap-2 lg:mt-0">
          <p className="min-w-0 text-xs leading-tight tabular-nums text-slate-400">{plant.data.moments[moment].clock} · simulated</p>
          <MomentStepper />
        </div>
        <div className="order-first flex gap-1 lg:order-first lg:mb-1.5">
          <button
            type="button" onClick={() => go("home")}
            className="flex items-center gap-1.5 rounded px-2.5 py-1.5 text-[13px] font-semibold text-slate-200 bg-slate-800 hover:bg-slate-700 hover:text-white lg:px-2 lg:py-1 lg:text-xs focus-visible:outline focus-visible:outline-2 focus-visible:outline-sky-400"
          >
            <span aria-hidden>←</span> All plants
          </button>
          <EvidenceButton plant={plant.key} stations={plant.data.stations.map((s) => ({ id: s.id, name: s.name }))} />
          <EngineeringButton plant={plant.key} kind={plant.id} />
          <ConnectionsButton plant={plant.key} />
          <CasesButton plant={plant.key} />
          <span className="flex flex-1 items-center px-1 text-[13px] font-semibold text-slate-100 lg:hidden">{plant.label}</span>
          <Account className="ml-auto lg:ml-2" />
        </div>
      </div>
      <div className="hidden flex-col items-end gap-2 lg:flex">
        <MomentTabs />
        <ModePills className="pointer-events-auto flex max-w-[60vw] flex-wrap justify-end gap-2" />
      </div>
    </header>
  );
}

/* ---------- panels for each view ---------- */

function StationList() {
  const plant = usePlant();
  const mode = useTwin((s) => s.mode);
  const moment = useTwin((s) => s.moment);
  const agentStep = useTwin((s) => s.agentStep);
  const select = useTwin((s) => s.select);
  const claim = useClaim();
  const live = useTwin((st) => st.liveTags);
  return (
    <ul className="mt-3 divide-y divide-slate-800 border-y border-slate-800">
      {plant.data.stations.map((s) => {
        const level = levelFor(plant, s.id, mode, moment, claim, agentStep, live);
        const line = tagLine(plant, s.id, mode, moment, claim, agentStep, live);
        return (
          <li key={s.id}>
            <button type="button" onClick={() => select(s.id)} className="flex w-full items-center gap-2.5 py-2 text-left text-sm hover:bg-slate-900 focus-visible:outline focus-visible:outline-2 focus-visible:outline-sky-400">
              <Dot color={LEVEL_COLOR[level]} />
              <span className="font-medium text-slate-100">{s.name}</span>
              <span className="ml-auto text-right text-xs text-slate-400">{line || s.system}</span>
            </button>
          </li>
        );
      })}
    </ul>
  );
}

function LivePanel() {
  const plant = usePlant();
  const view = plant.data.live[useTwin((s) => s.moment)];
  return (
    <>
      <Eyebrow>Live · {plant.data.product}</Eyebrow>
      <H2>{view.title}</H2>
      {view.tone ? <Callout tone={view.tone}>{view.text}</Callout> : <P>{view.text}</P>}
      <StationList />
    </>
  );
}

function YieldPanel() {
  const plant = usePlant();
  const moment = useTwin((s) => s.moment);
  const select = useTwin((s) => s.select);
  const stations = plant.data.stations;
  const total = stations.reduce((n, s) => n + s.copq[moment], 0);
  return (
    <>
      <Eyebrow>Yield and scrap</Eyebrow>
      <H2>Internal failures are costing about ₹{total} thousand a day</H2>
      <P>First-pass yield, scrap and the cost of poor quality at each station over {plant.data.yieldWindow}. Tap a row for the top defects.</P>
      <div className="mt-2 overflow-x-auto">
        <table className="w-full border-collapse text-left text-[13px] tabular-nums">
          <thead>
            <tr className="text-slate-400">
              <th className="border-b border-slate-700 py-1.5 font-medium">Station</th>
              <th className="border-b border-slate-700 py-1.5 pl-2 text-right font-medium">Yield</th>
              <th className="border-b border-slate-700 py-1.5 pl-2 text-right font-medium">Scrap</th>
              <th className="border-b border-slate-700 py-1.5 pl-2 text-right font-medium leading-tight">₹ thousand a day</th>
            </tr>
          </thead>
          <tbody>
            {stations.map((s) => {
              const level = levelFor(plant, s.id, "yield", moment, null, -1);
              const fpy = s.fpy[moment], scrap = s.scrap[moment];
              return (
                <tr key={s.id} className="cursor-pointer hover:bg-slate-900" onClick={() => select(s.id)}>
                  <td className="border-b border-slate-800 py-1.5"><span className="flex items-center gap-2"><Dot color={LEVEL_COLOR[level]} />{s.name}</span></td>
                  <td className="border-b border-slate-800 py-1.5 pl-2 text-right">{fpy == null ? "–" : `${fpy.toFixed(1)}%`}</td>
                  <td className="border-b border-slate-800 py-1.5 pl-2 text-right">{scrap == null ? "–" : `${scrap.toFixed(1)}%`}</td>
                  <td className="border-b border-slate-800 py-1.5 pl-2 text-right">{fpy == null ? "–" : s.copq[moment]}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      <Notes notes={plant.data.yieldView[moment].notes} />
    </>
  );
}

function FmeaPanel() {
  const plant = usePlant();
  const moment = useTwin((s) => s.moment);
  const select = useTwin((s) => s.select);
  const ranked = [...plant.data.stations].sort((a, b) => rpn(b, moment) - rpn(a, moment));
  return (
    <>
      <Eyebrow>FMEA risk</Eyebrow>
      <H2>Risk ranked by the plant&rsquo;s own data</H2>
      <P>Risk number = severity × occurrence × detection. Occurrence updates when the records show a failure mode happening.</P>
      <ul className="mt-3 divide-y divide-slate-800 border-y border-slate-800">
        {ranked.map((s) => {
          const f = s.fmea, level = levelFor(plant, s.id, "fmea", moment, null, -1);
          const moved = f.o[moment] !== f.o[0];
          return (
            <li key={s.id}>
              <button type="button" onClick={() => select(s.id)} className="flex w-full items-start gap-3 py-2 text-left hover:bg-slate-900 focus-visible:outline focus-visible:outline-2 focus-visible:outline-sky-400">
                <span className="mt-0.5 w-12 shrink-0 rounded px-1 py-0.5 text-center text-sm font-semibold tabular-nums text-slate-950" style={{ background: LEVEL_COLOR[level] }}>{rpn(s, moment)}</span>
                <span className="min-w-0">
                  <span className="block text-sm font-medium text-slate-100">{f.mode}</span>
                  <span className="block text-xs text-slate-400">
                    {s.name} · S {f.s} × O {f.o[moment]} × D {f.d}
                    {moved ? <span className="text-amber-400"> · occurrence was {f.o[0]}</span> : null}
                  </span>
                </span>
              </button>
            </li>
          );
        })}
      </ul>
      <Notes notes={plant.data.fmeaView[moment].notes} />
      <p className="mt-3 text-xs text-slate-500">{plant.fmeaNote}</p>
    </>
  );
}

function CapaPanel() {
  const plant = usePlant();
  const moment = useTwin((s) => s.moment);
  const select = useTwin((s) => s.select);
  const capa = plant.data.capa;
  if (moment < 2) {
    const view = plant.data.capaView[moment];
    return (
      <>
        <Eyebrow>Deviations and CAPA</Eyebrow>
        <H2>{view.title}</H2>
        {view.notes.length ? <Notes notes={view.notes} /> : <P>The twin checks the records against the control-plan rule at each station.</P>}
        {view.table ? (<><H3>{view.table.title}</H3><DataTable t={view.table} /></>) : null}
        {view.open ? <button type="button" onClick={() => select(view.open)} className={`mt-3 ${ghost}`}>Open the {plant.station[view.open].name.toLowerCase()} records</button> : null}
        <H3>Control-plan rules</H3>
        <ul className="mt-1 divide-y divide-slate-800 border-y border-slate-800">
          {plant.data.stations.map((s) => {
            const state = s.ruleState[moment];
            return (
              <li key={s.id} className="flex items-start gap-2.5 py-2 text-sm">
                <span className="mt-1"><Dot color={LEVEL_COLOR[state.level]} /></span>
                <span>
                  <span className="font-medium text-slate-100">{s.name}</span>
                  <span className="block text-xs text-slate-400">{s.rule}</span>
                  {state.level !== "ok" ? <span className="block text-xs font-medium" style={{ color: LEVEL_COLOR[state.level] }}>{state.text}</span> : null}
                </span>
              </li>
            );
          })}
        </ul>
      </>
    );
  }
  return (
    <>
      <Eyebrow>{capa.id} · open</Eyebrow>
      <H2>{capa.title}</H2>
      <Callout tone="bad">{capa.complaint}</Callout>
      <ol className="mt-3 space-y-2">
        {capa.steps.map((st, i) => {
          const color = st.status === "Done" ? LEVEL_COLOR.ok : st.status === "In progress" ? LEVEL_COLOR.warn : st.status === "Proposed" ? LEVEL_COLOR.info : LEVEL_COLOR.none;
          return (
            <li key={st.name} className="flex gap-3">
              <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-full border text-xs font-semibold tabular-nums" style={{ borderColor: color, color }}>{i + 1}</span>
              <span className="min-w-0 text-sm">
                <span className="font-medium text-slate-100">{st.name}</span>
                <span className="ml-2 text-xs" style={{ color }}>{st.status}</span>
                <span className="block text-slate-300">{st.text}</span>
              </span>
            </li>
          );
        })}
      </ol>
      <H3>Containment</H3>
      <DataTable t={capa.containment} />
      <RaiseServiceNow plant={plant.key} station={capa.station} lot={plant.data.claims[0]?.lot ?? ""} title={`${capa.id}: ${capa.title}`}
        description={[capa.complaint, ...capa.steps.map((st) => `${st.name} (${st.status}): ${st.text}`)].join("\n")} />
    </>
  );
}

function WarrantyPanel() {
  const plant = usePlant();
  const claim = useClaim();
  const setClaim = useTwin((s) => s.setClaim);
  const select = useTwin((s) => s.select);
  return (
    <>
      <Eyebrow>{plant.traceLabel}</Eyebrow>
      <H2>Follow a failed {plant.unit} back through the plant</H2>
      <div className="mt-3 flex flex-wrap gap-2">
        {plant.data.claims.map((c) => (
          <button key={c.id} type="button" onClick={() => setClaim(c.id)} aria-pressed={claim?.id === c.id} className={pill(claim?.id === c.id)}>
            {c.lot} · {c.title}
          </button>
        ))}
      </div>
      {claim && (
        <>
          <P>{claim.detail}</P>
          <ol className="mt-3 border-l border-slate-700 pl-4">
            {claim.stops.map((t) => {
              const color = t.flag === "bad" ? LEVEL_COLOR.bad : t.flag === "warn" ? LEVEL_COLOR.warn : LEVEL_COLOR.info;
              return (
                <li key={t.station} className="relative pb-3">
                  <span className="absolute -left-[21.5px] top-1.5 h-2.5 w-2.5 rounded-full" style={{ background: color }} aria-hidden />
                  <button type="button" onClick={() => select(t.station)} className="text-left hover:underline">
                    <span className="text-sm font-medium text-slate-100">{plant.station[t.station].name}</span>
                    <span className="ml-2 text-xs tabular-nums text-slate-400">{t.when}</span>
                  </button>
                  <span className={`block text-sm ${t.flag === "bad" ? "font-medium text-red-300" : t.flag === "warn" ? "text-amber-200" : "text-slate-300"}`}>{t.note}</span>
                </li>
              );
            })}
          </ol>
          <Callout tone="bad"><span className="font-semibold">Likely cause.</span> {claim.cause}</Callout>
        </>
      )}
    </>
  );
}

const CHIP: Record<string, string> = {
  clue: "bg-amber-500 text-slate-950",
  clear: "bg-slate-500 text-white",
  found: "bg-red-500 text-white",
  confirm: "bg-red-500 text-white",
  held: "bg-sky-500 text-slate-950",
};

type LiveRun = { mode: "claude" | "rules"; fallback?: string; steps: AgentStep[]; pulls: number; root: { station: string; tag: string } | null; affected: string[]; actions: string[] };

/** Score a live run against what the simulator planted: the fault station and the affected batches in the CAPA. */
function scoreLive(plant: Plant, r: LiveRun): Snapshot["agent"]["score"] {
  const truth = new Set(plant.data.capa.containment.rows.map((row) => String(row[0])));
  const hit = r.affected.filter((l) => truth.has(l)).length, extra = r.affected.length - hit;
  const rootOk = r.root?.station === plant.data.capa.station;
  const contain = truth.size ? Math.max(0, Math.round((20 * hit) / truth.size) - 2 * extra) : 0;
  const acts = r.actions.filter(Boolean).length;
  return [
    { what: "Root cause", note: rootOk ? `${plant.station[r.root!.station].name}: ${r.root!.tag}` : "The planted cause was not found", got: rootOk ? 40 : 0, of: 40 },
    { what: "Evidence", note: "Every step cites a record in the plant database", got: r.steps.length ? 15 : 0, of: 15 },
    { what: "Containment", note: `${hit} of ${truth.size} affected ${plant.unit}${plant.unit.endsWith("h") ? "es" : "s"} found` + (extra ? `, ${extra} extra` : ""), got: contain, of: 20 },
    { what: "Corrective action", note: acts ? r.actions.filter(Boolean).join("; ") : "None proposed", got: Math.min(15, acts * 4), of: 15 },
    { what: "Efficiency", note: `${r.pulls} record queries`, got: r.pulls <= 8 ? 10 : r.pulls <= 14 ? 7 : 4, of: 10 },
  ];
}

function LiveRunButton() {
  const plant = usePlant();
  const setLive = useTwin((s) => s.setLiveAgent);
  const play = useTwin((s) => s.playAgent);
  const live = useTwin((s) => s.liveAgent[plant.key]);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [last, setLast] = useState<LiveRun | null>(null);
  const [saved, setSaved] = useState<string | null>(null);
  const run = async () => {
    setBusy(true); setErr(null); setSaved(null);
    try {
      const r = await fetch(`/api/plant/${plant.key}/investigate`, { method: "POST", credentials: "same-origin" });
      if (!r.ok) throw new Error(String(r.status));
      const j = (await r.json()) as LiveRun;
      setLast(j);
      const who = j.mode === "claude" ? "Claude chose which records to pull" : "The rule-based investigator queried the records (add a model key and Claude runs it)";
      setLive(plant.key, {
        intro: `${who}, live, against this plant's database.`,
        note: (j.fallback ? j.fallback + " " : "") + `Live run, ${j.mode === "claude" ? "Claude" : "rule-based"}. Scored against the fault the simulator planted.`,
        steps: j.steps, score: scoreLive(plant, j),
      });
      setTimeout(play, 50);
    } catch { setErr("The live run failed. The plant database may still be starting; try again in a minute."); }
    setBusy(false);
  };
  return (
    <div className="mt-2 flex flex-wrap items-center gap-2">
      <button type="button" onClick={run} disabled={busy} className="rounded-md border border-emerald-500/70 bg-emerald-500/10 px-3 py-2 text-sm font-semibold text-emerald-200 hover:bg-emerald-500/20 disabled:opacity-50">
        {busy ? "Querying the records…" : "Run live on this plant's data"}
      </button>
      {live && <button type="button" onClick={() => setLive(plant.key, null)} className="text-xs text-slate-400 underline">Back to the scored example</button>}
      {live && last && !saved && <button type="button" onClick={async () => { try { const c = await saveRunAsCase(plant.key, last); setSaved(`Saved as ${c.number}. Open Cases to work on it.`); } catch (e) { setErr((e as Error).message); } }}
        className="rounded-md border border-slate-600 px-3 py-1.5 text-xs font-semibold text-slate-200 hover:border-sky-400">Save as case</button>}
      {saved && <p className="basis-full text-xs text-emerald-300">{saved}</p>}
      {err && <p className="basis-full text-xs text-red-300">{err}</p>}
    </div>
  );
}

function AgentPanel() {
  const plant = usePlant();
  const { intro, note, steps, score } = plant.data.agent;
  const step = useTwin((s) => s.agentStep);
  const playing = useTwin((s) => s.agentPlaying);
  const play = useTwin((s) => s.playAgent);
  const end = useRef<HTMLLIElement>(null);
  const result = useRef<HTMLDivElement>(null);
  const done = step >= steps.length;
  const shown = steps.slice(0, Math.min(step + 1, steps.length));
  const total = score.reduce((n, r) => n + r.got, 0);
  useEffect(() => {
    if (done) result.current?.scrollIntoView({ block: "start" }); // bring the score into view when the run ends
    else end.current?.scrollIntoView({ block: "nearest" });
  }, [step, done]);
  return (
    <>
      <Eyebrow>AI investigation</Eyebrow>
      <H2>{done ? `The run scored ${total} out of 100` : `An AI agent gets ${plant.trigger} and nothing else`}</H2>
      {step < 0 && <P>{intro}</P>}
      <div className="mt-3 flex gap-2">
        <button type="button" onClick={play} disabled={playing} className="rounded-md bg-sky-400 px-4 py-2 text-sm font-semibold text-slate-950 disabled:opacity-50">
          {step < 0 ? "Run the investigation" : playing ? "Investigating…" : "Run it again"}
        </button>
      </div>
      <LiveRunButton />
      <p className="mt-2 text-xs text-slate-500">{note}</p>
      {shown.length > 0 && (
        <ol className="mt-3 divide-y divide-slate-800 border-y border-slate-800">
          {shown.map((s, i) => (
            <li key={i} ref={i === shown.length - 1 ? end : undefined} className="grid grid-cols-[5.4rem_1fr] gap-x-3 py-2 text-sm">
              <span className={`row-span-2 self-start rounded px-1 py-0.5 text-center text-xs font-semibold ${CHIP[s.verdict]}`}>{s.chip}</span>
              <span><span className="font-medium text-slate-100">{plant.station[s.station].name}</span><span className="ml-2 text-xs text-slate-400">{s.system}</span></span>
              <span className="text-slate-300">{s.text}</span>
            </li>
          ))}
        </ol>
      )}
      {done && (
        <div ref={result}>
          <H3>How the simulator scored it: {total} out of 100</H3>
          <table className="mt-2 w-full border-collapse text-left text-[13px] tabular-nums">
            <tbody>
              {score.map((r) => (
                <tr key={r.what}>
                  <td className="border-b border-slate-800 py-1.5 pr-3"><span className="font-medium text-slate-100">{r.what}</span><span className="block text-xs text-slate-400">{r.note}</span></td>
                  <td className={`whitespace-nowrap border-b border-slate-800 py-1.5 text-right align-top ${r.got < r.of * 0.75 ? "font-semibold text-red-400" : "text-slate-200"}`}>{r.got} / {r.of}</td>
                </tr>
              ))}
              <tr><td className="py-2 font-semibold text-slate-50">Total</td><td className="whitespace-nowrap py-2 text-right font-semibold text-slate-50">{total} / 100</td></tr>
            </tbody>
          </table>
          <P>Each scored run is one training example. The next run hides a different fault.</P>
        </div>
      )}
    </>
  );
}

/* ---------- camera inspection ---------- */

type Box = [number, number, number, number];

function backdrop(g: CanvasRenderingContext2D, w: number, h: number) {
  g.fillStyle = "#0b1016"; g.fillRect(0, 0, w, h);
  g.strokeStyle = "#151c25"; g.lineWidth = 1;
  for (let x = 0; x < w; x += 24) { g.beginPath(); g.moveTo(x, 0); g.lineTo(x, h); g.stroke(); }
  for (let y = 0; y < h; y += 24) { g.beginPath(); g.moveTo(0, y); g.lineTo(w, y); g.stroke(); }
}

function verdict(g: CanvasRenderingContext2D, w: number, h: number, s: VisionSample, box: Box | null) {
  g.font = "600 13px ui-sans-serif, system-ui, sans-serif"; g.textBaseline = "top";
  if (box) {
    g.strokeStyle = "#ef4444"; g.lineWidth = 2; g.strokeRect(...box);
    const label = `${s.defect} ${s.conf.toFixed(2)}`;
    const tw = g.measureText(label).width + 10, top = Math.max(0, box[1] - 20);
    g.fillStyle = "#ef4444"; g.fillRect(box[0], top, tw, 20);
    g.fillStyle = "#fff"; g.fillText(label, box[0] + 5, top + 4);
  } else {
    g.fillStyle = "#34d399"; g.fillRect(w - 92, 12, 80, 22);
    g.fillStyle = "#04130d"; g.fillText(`OK ${s.conf.toFixed(2)}`, w - 84, 16);
  }
  g.fillStyle = "#94a3b8"; g.font = "12px ui-sans-serif, system-ui, sans-serif";
  g.fillText(`Lot ${s.lot} · camera 1`, 12, h - 22);
}

function drawBolt(g: CanvasRenderingContext2D, w: number, h: number, s: VisionSample) {
  const cy = h / 2;
  backdrop(g, w, h);
  g.fillStyle = "#9aa7b3";
  g.beginPath(); g.moveTo(70, cy - 34); g.lineTo(82, cy - 46); g.lineTo(128, cy - 46); g.lineTo(140, cy - 34); g.lineTo(140, cy + 34); g.lineTo(128, cy + 46); g.lineTo(82, cy + 46); g.lineTo(70, cy + 34); g.closePath(); g.fill();
  g.fillStyle = "#b4bfc9"; g.fillRect(140, cy - 22, 100, 44);
  g.fillStyle = "#a5b1bc"; g.fillRect(240, cy - 22, 170, 44);
  g.beginPath(); g.moveTo(410, cy - 22); g.lineTo(424, cy - 14); g.lineTo(424, cy + 14); g.lineTo(410, cy + 22); g.closePath(); g.fill();
  g.strokeStyle = "#6f7c88"; g.lineWidth = 2;
  for (let x = 246; x < 410; x += 9) { g.beginPath(); g.moveTo(x, cy - 22); g.lineTo(x + 5, cy + 22); g.stroke(); }
  g.fillStyle = "rgba(255,255,255,0.22)"; g.fillRect(140, cy - 16, 270, 5);
  let box: Box | null = null;
  if (s.zone === "head") {
    g.strokeStyle = "#1c232b"; g.lineWidth = 2.5;
    g.beginPath(); g.moveTo(92, cy - 40); g.lineTo(101, cy - 18); g.lineTo(95, cy - 4); g.lineTo(106, cy + 14); g.stroke();
    box = [80, cy - 50, 40, 74];
  } else if (s.zone === "thread") {
    g.fillStyle = "#56626d"; g.fillRect(318, cy - 22, 42, 16);
    g.fillStyle = "#7d8994"; g.fillRect(322, cy - 20, 34, 6);
    box = [308, cy - 32, 62, 36];
  } else if (s.zone === "shank") {
    g.fillStyle = "#c98a4b"; g.beginPath(); g.ellipse(190, cy + 6, 22, 11, 0.2, 0, Math.PI * 2); g.fill();
    box = [160, cy - 12, 60, 36];
  }
  verdict(g, w, h, s, box);
}

function drawCover(g: CanvasRenderingContext2D, w: number, h: number, s: VisionSample) {
  const x0 = 110, y0 = 34, x1 = 370, y1 = 166;
  backdrop(g, w, h);
  g.fillStyle = "#8e9399"; g.beginPath(); g.roundRect(x0, y0, x1 - x0, y1 - y0, 16); g.fill();
  g.fillStyle = "#a9aeb3";
  for (let x = x0 + 44; x < x1 - 100; x += 23) g.fillRect(x, y0 + 20, 5, y1 - y0 - 40);
  g.fillStyle = "#787d83"; g.fillRect(x1 - 86, h / 2 - 22, 56, 44);
  for (const [cx, cy] of [[x0 + 19, y0 + 19], [x1 - 19, y0 + 19], [x0 + 19, y1 - 19], [x1 - 19, y1 - 19]]) {
    g.fillStyle = "#64696f"; g.beginPath(); g.arc(cx, cy, 7, 0, Math.PI * 2); g.fill();
    g.fillStyle = "#23272c"; g.beginPath(); g.arc(cx, cy, 3, 0, Math.PI * 2); g.fill();
  }
  let box: Box | null = null;
  if (s.zone === "corner") { // short shot: the far corner did not fill
    g.fillStyle = "#0b1016"; g.beginPath(); g.moveTo(x1 + 4, y1 + 4); g.ellipse(x1 + 4, y1 + 4, 60, 46, 0, Math.PI, Math.PI * 1.5); g.closePath(); g.fill();
    box = [x1 - 62, y1 - 48, 68, 54];
  } else if (s.zone === "burn") { // trapped gas scorched the end of fill
    g.fillStyle = "#6a4c38"; g.beginPath(); g.ellipse(x1 - 48, y0 + 17, 20, 9, -0.3, 0, Math.PI * 2); g.fill();
    g.fillStyle = "#3d2c22"; g.beginPath(); g.ellipse(x1 - 46, y0 + 16, 11, 5, -0.3, 0, Math.PI * 2); g.fill();
    box = [x1 - 74, y0 + 2, 52, 30];
  } else if (s.zone === "flash") { // a thin fin of plastic along the parting line
    g.fillStyle = "#c3c7cb"; g.fillRect(x0 + 78, y0 - 5, 76, 5);
    box = [x0 + 72, y0 - 11, 88, 16];
  }
  verdict(g, w, h, s, box);
}

function VisionFeed() {
  const url = process.env.NEXT_PUBLIC_SIM_URL;
  const { part, samples } = usePlant().data.vision!; // shown only at a plant's camera station
  const ref = useRef<HTMLCanvasElement>(null);
  const [i, setI] = useState(0);
  useEffect(() => {
    if (url) return;
    const t = setInterval(() => setI((n) => n + 1), 1700);
    return () => clearInterval(t);
  }, [url]);
  const s = samples[i % samples.length];
  useEffect(() => {
    const cv = ref.current;
    const g = cv?.getContext("2d");
    if (!cv || !g || url) return;
    (part === "cover" ? drawCover : drawBolt)(g, cv.width, cv.height, s);
  }, [s, part, url]);
  return (
    <section>
      <H3>Camera inspection</H3>
      {url ? (
        // eslint-disable-next-line @next/next/no-img-element
        <img src={`${url}/vision/stream?part=${part}`} alt="Live camera inspection with detected defects outlined" className="mt-2 w-full rounded-md border border-slate-700" />
      ) : (
        <canvas ref={ref} width={480} height={200} className="mt-2 w-full rounded-md border border-slate-700" role="img" aria-label={`Simulated camera frame. Lot ${s.lot}: ${s.defect}.`} />
      )}
      <p className="mt-1.5 text-xs leading-relaxed text-slate-400">
        {url
          ? "Live from the vision service. OpenCV compares each frame with a good part and outlines what differs."
          : "Simulated camera. Start twin/sim and set NEXT_PUBLIC_SIM_URL to see OpenCV detect defects on generated images."}
      </p>
    </section>
  );
}

/* ---------- one machine ---------- */

function StationPanel({ id }: { id: string }) {
  const plant = usePlant();
  const mode = useTwin((st) => st.mode);
  const moment = useTwin((st) => st.moment);
  const select = useTwin((st) => st.select);
  const s = plant.station[id];
  if (!s) return null;
  const f = s.fmea, alert = s.alert[moment], trend = s.trend[moment], state = s.ruleState[moment];
  const fpy = s.fpy[moment], scrap = s.scrap[moment];
  return (
    <>
      <div className="flex items-start justify-between gap-3">
        <div>
          <Eyebrow>{s.system}</Eyebrow>
          <H2>{s.name}</H2>
        </div>
        <button type="button" onClick={() => select(null)} className="rounded-md border border-slate-600 px-3 py-1.5 text-sm font-medium text-slate-100 hover:border-slate-400 focus-visible:outline focus-visible:outline-2 focus-visible:outline-sky-400">Close</button>
      </div>

      {alert ? <Callout tone={alert.tone}>{alert.text}</Callout> : null}

      <StationData plant={plant.key} station={id} name={s.name} />

      {mode === "yield" && (
        <>
          {s.paretos[moment].map((pareto) => (
            <section key={pareto.title}>
              <H3>{pareto.title}</H3>
              {pareto.items.length === 0 ? <P>Nothing recorded.</P> : (
                <ul className="mt-2 space-y-1.5">
                  {pareto.items.map((d) => (
                    <li key={d.name} className="text-[13px]">
                      <span className="flex justify-between text-slate-200"><span>{d.name}</span><span className="tabular-nums text-slate-400">{d.pct}%</span></span>
                      <span className="mt-0.5 block h-1.5 rounded-sm bg-slate-800"><span className="block h-1.5 rounded-sm bg-amber-400" style={{ width: `${d.pct}%` }} /></span>
                    </li>
                  ))}
                </ul>
              )}
            </section>
          ))}
          {fpy != null && scrap != null ? <P>Yield {fpy.toFixed(1)}%, scrap {scrap.toFixed(1)}%, about ₹{s.copq[moment]} thousand a day.</P> : <P>No rejects are counted at this station.</P>}
        </>
      )}

      {(mode === "fmea" || mode === "capa") && (
        <>
          <H3>{mode === "fmea" ? "Highest-risk failure mode" : "Control-plan rule"}</H3>
          {mode === "capa" && <P>{s.rule}. <span style={{ color: LEVEL_COLOR[state.level] }}>{state.text}.</span></P>}
          <dl className="mt-2 grid grid-cols-[auto_1fr] gap-x-4 gap-y-1 text-[13px]">
            <dt className="text-slate-400">Failure mode</dt><dd className="text-slate-100">{f.mode}</dd>
            <dt className="text-slate-400">Effect</dt><dd className="text-slate-200">{f.effect}</dd>
            <dt className="text-slate-400">Cause</dt><dd className="text-slate-200">{f.cause}</dd>
            <dt className="text-slate-400">Control</dt><dd className="text-slate-200">{f.control}</dd>
            <dt className="text-slate-400">Risk number</dt>
            <dd className="tabular-nums text-slate-100">S {f.s} × O {f.o[moment]} × D {f.d} = <span className="font-semibold">{rpn(s, moment)}</span></dd>
          </dl>
        </>
      )}

      <H3>Records</H3>
      <dl className="mt-2 grid grid-cols-[auto_1fr] gap-x-4 gap-y-1 text-[13px]">
        {s.facts[moment].map(([k, v]) => (
          <div key={k} className="contents"><dt className="text-slate-400">{k}</dt><dd className="tabular-nums text-slate-200">{v}</dd></div>
        ))}
      </dl>
      <DataTable t={s.records[moment]} />

      {trend && trend.points.length > 1 ? (<><H3>{trend.title}, {trend.unit}</H3><TrendChart t={trend} /></>) : null}

      {plant.data.vision?.station === id && <VisionFeed />}
    </>
  );
}

/* ---------- frame ---------- */

function FxSwitch() {
  const fx = useTwin((s) => s.fx);
  const setFx = useTwin((s) => s.setFx);
  const opts: { id: Fx; label: string }[] = [{ id: "high", label: "High" }, { id: "medium", label: "Medium" }, { id: "low", label: "Low" }];
  return (
    <div className="flex items-center gap-1" role="group" aria-label="Graphics quality">
      <span className="mr-1">Graphics</span>
      {opts.map((o) => (
        <button key={o.id} type="button" onClick={() => setFx(o.id)} aria-pressed={fx === o.id} className={`rounded px-2 py-1 ${fx === o.id ? "bg-slate-700 text-white" : "text-slate-400 hover:text-white"}`}>{o.label}</button>
      ))}
    </div>
  );
}

export default function Hud() {
  const plant = usePlant();
  const mode = useTwin((s) => s.mode);
  const selected = useTwin((s) => s.selected);
  const playing = useTwin((s) => s.agentPlaying);
  const stepAgent = useTwin((s) => s.stepAgent);
  const loadFeed = useTwin((s) => s.loadFeed);
  const issues = useTwin((s) => s.issues);
  const openIssue = useTwin((s) => s.openIssue);
  const chatOpen = useTwin((s) => s.chatOpen);
  const panelOpen = useTwin((s) => s.panelOpen);
  const setPanelOpen = useTwin((s) => s.setPanelOpen);
  useEffect(() => { loadFeed(); }, [loadFeed]);
  // clicking a station that has a detected issue opens the "Issue detected" pop-up
  useEffect(() => {
    if (mode !== "feed" || !selected) return;
    const hit = issues.find((i) => i.station === selected);
    if (hit) openIssue(hit.id);
  }, [mode, selected, issues, openIssue]);
  useEffect(() => {
    if (!playing) return;
    const t = setInterval(stepAgent, 2600);
    return () => clearInterval(t);
  }, [playing, stepAgent]);

  return (
    <>
      <TopBar />
      <ModePills className={`twin-scroll absolute inset-x-0 ${panelOpen ? "bottom-[44dvh]" : "bottom-16"} z-30 flex gap-2 overflow-x-auto bg-gradient-to-t from-slate-950/90 to-transparent px-3 pb-2 pt-6 lg:hidden`} />
      {!panelOpen && (
        <button type="button" onClick={() => setPanelOpen(true)} className="absolute bottom-4 left-4 z-30 flex items-center gap-2 rounded-full border border-slate-600 bg-slate-950/92 px-4 py-2 text-sm font-semibold text-slate-100 shadow-lg backdrop-blur hover:border-sky-400">
          <span aria-hidden>☰</span> Show details
        </button>
      )}
      <aside className={`${panelOpen ? "flex" : "hidden"} absolute inset-x-0 bottom-0 z-30 h-[44dvh] flex-col border-t border-slate-700 bg-slate-950 lg:inset-x-auto lg:bottom-4 lg:left-4 lg:top-[7.5rem] lg:h-auto lg:w-[380px] lg:rounded-xl lg:border lg:bg-slate-950/88 lg:backdrop-blur`}>
        <button type="button" onClick={() => setPanelOpen(false)} aria-label="Hide the details panel" title="Hide panel"
          className="absolute right-2 top-2 z-10 grid h-7 w-7 place-items-center rounded-md border border-slate-700 bg-slate-900 text-slate-300 hover:text-white">«</button>
        <div className="twin-scroll min-h-0 flex-1 overflow-y-auto px-4 py-3 pr-10">
          {selected && mode !== "feed" ? <StationPanel id={selected} /> : (
            <>
              {mode === "feed" && <FeedPanel />}
              {mode === "live" && <LivePanel />}
              {mode === "yield" && <YieldPanel />}
              {mode === "fmea" && <FmeaPanel />}
              {mode === "capa" && <CapaPanel />}
              {mode === "warranty" && <WarrantyPanel />}
              {mode === "agent" && <AgentPanel />}
            </>
          )}
        </div>
        <footer className="flex items-center justify-between gap-2 border-t border-slate-800 px-4 py-1.5 text-xs text-slate-400">
          <span>Simulated data · seed {plant.data.seed}</span>
          <FxSwitch />
        </footer>
      </aside>
      {mode === "feed" && <IssuePopup />}
      {chatOpen && <ChatDock />}
      <Maya className={`absolute right-3 lg:bottom-4 lg:right-4 ${panelOpen ? "bottom-[calc(44dvh+0.75rem)]" : "bottom-4"}`} />
    </>
  );
}
