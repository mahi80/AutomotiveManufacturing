"use client";

// The landing page: what the product does, one plant shown in the hero, every plant as a block, and the architecture.
import { useState } from "react";
import Roi from "./Roi";
import { PLANTS, PLANT_LIST, type Plant } from "@/lib/plants";
import { go } from "@/lib/nav";
import Account from "./Account";
import Maya from "./Maya";
import { YourPlants } from "./PlantBuilder";

const BASE = process.env.NEXT_PUBLIC_BASE ?? "";

function Shot({ src, alt, className = "" }: { src: string; alt: string; className?: string }) {
  const [ok, setOk] = useState(true);
  return (
    <div className={`relative overflow-hidden bg-[#c3cad2] ${className}`}>
      {ok && <img src={src} alt={alt} loading="lazy" onError={() => setOk(false)} className="h-full w-full object-cover" />}
    </div>
  );
}

function Mark() {
  return (
    <svg viewBox="0 0 32 32" width="30" height="30" aria-hidden>
      <path d="M16 2 28 9v14l-12 7L4 23V9z" fill="#14181d" />
      <path d="M16 9.5 22 13v6l-6 3.5-6-3.5v-6z" fill="none" stroke="#f5a524" strokeWidth="2.2" />
      <circle cx="16" cy="16" r="2.2" fill="#f5a524" />
    </svg>
  );
}

function Hero() {
  return (
    <section className="grid items-center gap-10 pb-16 pt-6 lg:grid-cols-[1fr_1.15fr] lg:gap-14 lg:pt-12">
      <div>
        <h1 className="text-[40px] font-semibold leading-[1.05] tracking-[-0.02em] text-[#14181d] sm:text-[52px] lg:text-[60px]">
          Find the cause before the customer does.
        </h1>
        <p className="mt-5 max-w-[34rem] text-[17px] leading-relaxed text-[#4a525c]">
          A 3D twin of your line, fed read-only from SAP and Ignition. When something drifts on the night shift, an AI agent traces it to the station, the cause and every lot at risk, and cites a record for each claim. An engineer approves the 8D.
        </p>
        <div className="mt-8 flex flex-wrap items-center gap-3">
          <button type="button" onClick={() => go("steel")} className="rounded-lg bg-[#14181d] px-5 py-3 text-[15px] font-semibold text-white shadow-sm transition hover:bg-[#2a313a] focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#f5a524]">Open the steel plant</button>
          <button type="button" onClick={() => go("arch")} className="rounded-lg border border-[#c9ced5] bg-white px-5 py-3 text-[15px] font-semibold text-[#14181d] transition hover:border-[#14181d] focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#f5a524]">See how data flows</button>
        </div>
        <p className="mt-6 text-[13px] text-[#6b737d]">Simulated plants and data. No customer system is connected.</p>
      </div>

      <figure id="video" className="relative">
        <div className="overflow-hidden rounded-2xl border border-[#c9ced5] bg-white p-2 shadow-[0_30px_60px_-30px_rgba(20,24,29,0.45)]">
          <div className="flex items-center gap-1.5 px-2 pb-2 pt-1">
            <span className="h-2.5 w-2.5 rounded-full bg-[#e5e7eb]" /><span className="h-2.5 w-2.5 rounded-full bg-[#e5e7eb]" /><span className="h-2.5 w-2.5 rounded-full bg-[#e5e7eb]" />
            <span className="ml-3 text-xs font-medium text-[#6b737d]">What it does for your plant · 2 min</span>
          </div>
          <video controls playsInline preload="metadata" poster={`${BASE}/thumbs/demo-poster.jpg`} className="aspect-[16/9] w-full rounded-xl bg-[#14181d]">
            <source src={`${BASE}/media/demo.mp4`} type="video/mp4" />
          </video>
        </div>
        <figcaption className="mt-3 flex flex-wrap items-center justify-between gap-2 px-1 text-[13px] text-[#4a525c]">
          <span>A night-shift fault traced to its cause, with voice-over. Simulated plant.</span>
          <button type="button" onClick={() => go("steel")} className="font-semibold text-[#14181d] underline decoration-[#f5a524] decoration-2 underline-offset-4">Try the live twin</button>
        </figcaption>
      </figure>
    </section>
  );
}

const STEPS = [
  { t: "Connect, read-only", d: "A read-only SAP user and an Ignition subscription. Nothing is written back, nothing new on the line." },
  { t: "Model the plant once", d: "Stations, lots, readings and rules from your control plan, in one plant model that every site reuses." },
  { t: "Investigate and approve", d: "The agent tests each possible cause against records, scopes the lots at risk and drafts the 8D for an engineer to sign." },
];

function How() {
  return (
    <section aria-labelledby="how" className="border-y border-[#d9dde2] py-12">
      <h2 id="how" className="text-sm font-semibold text-[#6b737d]">How it works</h2>
      <ol className="mt-6 grid gap-8 md:grid-cols-3">
        {STEPS.map((s, i) => (
          <li key={s.t} className="flex gap-4">
            <span className="grid h-9 w-9 flex-none place-items-center rounded-full border-2 border-[#14181d] text-sm font-semibold text-[#14181d]">{i + 1}</span>
            <div>
              <h3 className="text-[17px] font-semibold text-[#14181d]">{s.t}</h3>
              <p className="mt-1.5 text-[15px] leading-relaxed text-[#4a525c]">{s.d}</p>
            </div>
          </li>
        ))}
      </ol>
    </section>
  );
}

function PlantCard({ p }: { p: Plant }) {
  return (
    <button type="button" onClick={() => go(p.id)} style={{ ["--accent" as string]: p.blurb.accent }}
      className="plant-card group flex flex-col overflow-hidden rounded-2xl border border-[#d9dde2] bg-white text-left focus-visible:outline-none">
      <Shot src={`${BASE}/thumbs/${p.id}.jpg`} alt={`3D view of the ${p.label.toLowerCase()} plant`} className="aspect-[16/9]" />
      <div className="h-1 w-full" style={{ background: p.blurb.accent }} />
      <div className="flex flex-1 flex-col p-5">
        <div className="flex items-baseline justify-between gap-3">
          <h3 className="text-xl font-semibold text-[#14181d]">{p.label}</h3>
          <span className="text-xs font-medium text-[#6b737d]">{p.data.stations.length} stations</span>
        </div>
        <p className="mt-0.5 text-sm text-[#6b737d]">{p.data.product}</p>
        <p className="mt-4 text-[14.5px] leading-snug text-[#2b3138]">{p.blurb.fault}</p>
        <p className="mt-3 text-xs leading-relaxed text-[#6b737d]">{p.blurb.systems}</p>
        <span className="mt-auto pt-4 text-sm font-semibold text-[#14181d] underline-offset-4 group-hover:underline">Open the 3D twin</span>
      </div>
    </button>
  );
}

function ArchBand() {
  return (
    <button type="button" onClick={() => go("arch")} className="plant-card group grid w-full overflow-hidden rounded-2xl border border-[#d9dde2] bg-white text-left focus-visible:outline-none md:grid-cols-[1.1fr_1fr]" style={{ ["--accent" as string]: "#0284c7" }}>
      <Shot src={`${BASE}/thumbs/architecture.jpg`} alt="3D view of the data architecture" className="aspect-[16/9] md:aspect-auto md:min-h-[300px]" />
      <div className="flex flex-col p-6 lg:p-8">
        <p className="text-sm font-semibold text-[#0369a1]">For the CIO and IT team</p>
        <h3 className="mt-1 text-2xl font-semibold tracking-tight text-[#14181d]">How the data flows, and where it runs</h3>
        <p className="mt-3 text-[15px] leading-relaxed text-[#4a525c]">SAP and Ignition stay as they are. Read-only connectors feed one plant model, served by Ontop over Postgres. The agent investigates over it, every claim is checked against a record, and a person approves. A second tab shows the same design on Azure, AWS or Google Cloud, with a narrated tour.</p>
        <ul className="mt-4 flex flex-wrap gap-1.5 text-xs font-medium text-[#334155]">
          {["SAP OData / CDS", "Ignition MQTT", "Ontop", "LangGraph", "Evidence check", "Azure · AWS · GCP"].map((t) => (
            <li key={t} className="rounded-md bg-[#eef1f4] px-2 py-1">{t}</li>
          ))}
        </ul>
        <span className="mt-auto pt-5 text-sm font-semibold text-[#14181d] underline-offset-4 group-hover:underline">Open the architecture</span>
      </div>
    </button>
  );
}

export default function Home() {
  return (
    <main className="home min-h-dvh w-full overflow-y-auto bg-[#eef0f2] text-[#14181d]">
      <div className="mx-auto max-w-[1200px] px-5 lg:px-8">
        <nav className="flex items-center justify-between gap-3 py-5" aria-label="Main">
          <span className="flex items-center gap-2.5 text-[15px] font-semibold"><Mark />Plant twins</span>
          <div className="flex items-center gap-1 text-sm font-medium text-[#4a525c]">
            <a href="#video" className="hidden rounded-md px-3 py-1.5 hover:bg-white sm:block">Video</a>
            <a href="#plants" className="hidden rounded-md px-3 py-1.5 hover:bg-white sm:block">Plants</a>
            <a href="#roi" className="hidden rounded-md px-3 py-1.5 hover:bg-white sm:block">ROI</a>
            <button type="button" onClick={() => go("arch")} className="hidden rounded-md px-3 py-1.5 hover:bg-white sm:block">Architecture</button>
            <Account className="ml-2 !border-[#d9dde2] !bg-white [&_span]:!text-[#4a525c]" />
          </div>
        </nav>

        <Hero />
        <How />

        <section id="plants" aria-labelledby="plants-h" className="py-12">
          <div className="flex flex-wrap items-end justify-between gap-3">
            <h2 id="plants-h" className="text-[28px] font-semibold tracking-tight">Seven plants, one fault each</h2>
            <p className="max-w-md text-[15px] text-[#4a525c]">Each twin shows a normal shift, the fault nobody notices, the customer rejection and the investigation.</p>
          </div>
          <div className="mt-7 grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
            {PLANT_LIST.map((p) => <PlantCard key={p.id} p={p} />)}
            <a href="#your-plants" className="flex flex-col justify-center rounded-2xl border border-dashed border-[#c9ced5] p-6 text-[15px] leading-relaxed text-[#4a525c] hover:border-[#14181d]">
              <p className="font-semibold text-[#14181d]">Your plant</p>
              <p className="mt-1.5">Lay out your own line below, with as many or as few machines as it has. The twin, records and investigation follow it.</p>
            </a>
          </div>
        </section>

        <YourPlants />

        <Roi />

        <section aria-label="Architecture" className="pb-16">
          <ArchBand />
        </section>

        <footer className="flex flex-wrap items-center justify-between gap-2 border-t border-[#d9dde2] py-6 pb-24 text-xs text-[#6b737d]">
          <span>All plant data on this site is simulated.</span>
          <span>Read-only by design: nothing is written to SAP or the PLCs.</span>
        </footer>
      </div>
      <Maya className="fixed bottom-4 right-4" />
    </main>
  );
}
