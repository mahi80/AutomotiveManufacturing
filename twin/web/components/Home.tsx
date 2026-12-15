"use client";

// The home screen: one block per plant, and one for the architecture. A block opens its own full-screen view.
import { useState } from "react";
import { PLANT_LIST, type Plant } from "@/lib/plants";
import { go } from "@/lib/nav";
import Account from "./Account";
import Maya from "./Maya";

const BASE = process.env.NEXT_PUBLIC_BASE ?? "";

function Thumb({ src, accent, label }: { src: string; accent: string; label: string }) {
  const [ok, setOk] = useState(true);
  return (
    <div className="relative aspect-[16/9] overflow-hidden rounded-t-xl bg-slate-900" style={{ background: `radial-gradient(120% 90% at 30% 20%, ${accent}33, #0a0f14 70%)` }}>
      {ok && <img src={src} alt={label} loading="lazy" onError={() => setOk(false)} className="h-full w-full object-cover" />}
      <div className="pointer-events-none absolute inset-x-0 bottom-0 h-1/2 bg-gradient-to-t from-[#0b1118] to-transparent" />
    </div>
  );
}

function PlantCard({ p }: { p: Plant }) {
  const steps = p.blurb.flow.split(" → ");
  return (
    <button type="button" onClick={() => go(p.id)} style={{ ["--accent" as string]: p.blurb.accent }}
      className="plant-card group flex flex-col overflow-hidden rounded-xl border border-slate-800 bg-[#0b1118] text-left focus-visible:outline-none">
      <Thumb src={`${BASE}/thumbs/${p.id}.jpg`} accent={p.blurb.accent} label={`3D view of the ${p.label.toLowerCase()} plant`} />
      <div className="-mt-8 relative flex flex-1 flex-col px-4 pb-4">
        <div className="flex items-end justify-between gap-2">
          <h2 className="text-xl font-semibold text-slate-50">{p.label}</h2>
          <span className="rounded-full px-2 py-0.5 text-[11px] font-semibold text-slate-950" style={{ background: p.blurb.accent }}>{p.data.stations.length} stations</span>
        </div>
        <p className="mt-0.5 text-[13px] text-slate-400">{p.data.product}</p>
        <ol className="mt-3 flex flex-wrap items-center gap-x-1 gap-y-1 text-[11.5px] text-slate-300">
          {steps.map((s, i) => (
            <li key={s} className="flex items-center gap-1">
              <span className="rounded bg-slate-800/80 px-1.5 py-0.5">{s}</span>
              {i < steps.length - 1 && <span aria-hidden className="text-slate-600">›</span>}
            </li>
          ))}
        </ol>
        <p className="mt-3 text-[13px] leading-snug text-slate-200"><span className="font-semibold" style={{ color: p.blurb.accent }}>Hidden fault: </span>{p.blurb.fault}</p>
        <p className="mt-2 text-xs text-slate-500">{p.blurb.systems}</p>
        <span className="mt-auto pt-3 text-sm font-semibold text-slate-100 group-hover:underline">Open the 3D twin</span>
      </div>
    </button>
  );
}

function ArchCard() {
  return (
    <button type="button" onClick={() => go("arch")} style={{ ["--accent" as string]: "#38bdf8" }}
      className="plant-card group flex flex-col overflow-hidden rounded-xl border border-sky-800/70 bg-[#08131d] text-left focus-visible:outline-none">
      <Thumb src={`${BASE}/thumbs/architecture.jpg`} accent="#38bdf8" label="3D view of the data architecture" />
      <div className="-mt-8 relative flex flex-1 flex-col px-4 pb-4">
        <h2 className="text-xl font-semibold text-slate-50">How the data flows</h2>
        <p className="mt-0.5 text-[13px] text-sky-300">For the CIO and IT team</p>
        <p className="mt-3 text-[13px] leading-snug text-slate-200">SAP and Ignition stay as they are. Read-only connectors feed one plant model (ontology over Ontop). The AI investigates over it, every claim is checked against a record, and an engineer approves.</p>
        <ul className="mt-3 flex flex-wrap gap-1.5 text-[11.5px]">
          {["SAP OData / CDS", "Ignition MQTT", "Ontop virtual graph", "LangGraph agent", "Evidence check", "Human approval"].map((t) => (
            <li key={t} className="rounded border border-sky-900 bg-sky-950/40 px-1.5 py-0.5 text-sky-200">{t}</li>
          ))}
        </ul>
        <span className="mt-auto pt-3 text-sm font-semibold text-slate-100 group-hover:underline">Open the live architecture</span>
      </div>
    </button>
  );
}

export default function Home() {
  return (
    <main className="min-h-dvh w-full overflow-y-auto bg-[#070c12] text-slate-100">
      <div className="mx-auto max-w-7xl px-4 pb-16 pt-8 lg:px-8 lg:pt-12">
        <div className="flex items-center justify-between gap-3">
          <p className="text-sm font-semibold text-amber-300">AI quality investigation · plant twins</p>
          <Account />
        </div>
        <header className="max-w-3xl">
          <h1 className="mt-2 text-3xl font-semibold leading-tight tracking-tight text-slate-50 lg:text-[44px]">A fault on the night shift, a complaint a week later. Watch the AI trace it back.</h1>
          <p className="mt-3 text-base leading-relaxed text-slate-400">Each plant below is a 3D twin running on simulated SAP and Ignition data. Open one to see the line, the fault nobody noticed, the customer rejection and the investigation that finds the cause and the affected lots.</p>
        </header>
        <section aria-label="Plants and architecture" className="mt-8 grid gap-5 sm:grid-cols-2 xl:grid-cols-3">
          <ArchCard />
          {PLANT_LIST.map((p) => <PlantCard key={p.id} p={p} />)}
        </section>
        <p className="mt-10 text-xs text-slate-500">All plant data on this site is simulated. No customer system is connected.</p>
      </div>
      <Maya className="fixed bottom-4 right-4" />
    </main>
  );
}
