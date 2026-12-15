"use client";
// What the tool could save one plant a year, from the plant's own numbers. Every input is editable and every
// formula is shown, so a CFO can check it. The default figures are illustrative assumptions, not results.
import { useMemo, useState } from "react";

type Inputs = { units: number; claimRate: number; costPerClaim: number; escapeShare: number; avoided: number; investigations: number; daysEach: number; dayCost: number; faster: number; price: number };
const PRESETS: Record<string, { label: string; v: Inputs }> = {
  car: { label: "Car plant", v: { units: 150000, claimRate: 2.0, costPerClaim: 15000, escapeShare: 30, avoided: 40, investigations: 80, daysEach: 6, dayCost: 12000, faster: 70, price: 6000000 } },
  tractor: { label: "Tractor plant", v: { units: 40000, claimRate: 4.0, costPerClaim: 20000, escapeShare: 30, avoided: 40, investigations: 50, daysEach: 7, dayCost: 10000, faster: 70, price: 4000000 } },
  backhoe: { label: "Backhoe loader plant", v: { units: 12000, claimRate: 6.0, costPerClaim: 45000, escapeShare: 30, avoided: 40, investigations: 40, daysEach: 8, dayCost: 12000, faster: 70, price: 4000000 } },
  supplier: { label: "Auto parts supplier", v: { units: 2000000, claimRate: 0.05, costPerClaim: 25000, escapeShare: 40, avoided: 40, investigations: 60, daysEach: 5, dayCost: 9000, faster: 70, price: 3000000 } },
};
const FIELDS: { k: keyof Inputs; label: string; unit: string; step: number; money?: boolean; help: string }[] = [
  { k: "units", label: "Units shipped a year", unit: "", step: 1000, help: "Cars, tractors, machines or parts" },
  { k: "claimRate", label: "Warranty claims", unit: "% of units", step: 0.1, help: "Claims in the warranty period" },
  { k: "costPerClaim", label: "Cost per claim", unit: "", step: 1000, money: true, help: "Parts, labour, transport, admin" },
  { k: "escapeShare", label: "Claims from a process fault", unit: "%", step: 5, help: "Faults that were in the plant's own data" },
  { k: "avoided", label: "Of those, caught before shipping", unit: "%", step: 5, help: "Assumption: rule breaks flagged the same night" },
  { k: "investigations", label: "Investigations a year", unit: "", step: 5, help: "8Ds and field failure analyses" },
  { k: "daysEach", label: "Engineer days each, today", unit: "days", step: 1, help: "Joining SAP, Ignition and spreadsheets" },
  { k: "dayCost", label: "Cost per engineer day", unit: "", step: 1000, money: true, help: "Loaded cost" },
  { k: "faster", label: "Time saved per investigation", unit: "%", step: 5, help: "Assumption" },
  { k: "price", label: "Solution cost a year", unit: "", step: 100000, money: true, help: "Assumption: subscription and cloud" },
];
const INR_PER_USD = 85;

export default function Roi() {
  const [preset, setPreset] = useState("car");
  const [v, setV] = useState<Inputs>(PRESETS.car.v);
  const [usd, setUsd] = useState(false);
  const k = usd ? 1 / INR_PER_USD : 1;
  const money = (x: number) => usd
    ? `$${Math.round(x * k).toLocaleString("en-US")}`
    : x >= 1e7 ? `₹${(x / 1e7).toFixed(2)} crore` : x >= 1e5 ? `₹${(x / 1e5).toFixed(1)} lakh` : `₹${Math.round(x).toLocaleString("en-IN")}`;
  const r = useMemo(() => {
    const claims = (v.units * v.claimRate) / 100;
    const avoidedClaims = claims * (v.escapeShare / 100) * (v.avoided / 100);
    const warranty = avoidedClaims * v.costPerClaim;
    const days = v.investigations * v.daysEach * (v.faster / 100);
    const engineering = days * v.dayCost;
    const total = warranty + engineering;
    return { claims, avoidedClaims, warranty, days, engineering, total, net: total - v.price, payback: total > 0 ? (12 * v.price) / total : Infinity, multiple: v.price > 0 ? total / v.price : 0 };
  }, [v]);
  const set = (key: keyof Inputs, x: number) => setV((o) => ({ ...o, [key]: Number.isFinite(x) ? Math.max(0, x) : 0 }));

  return (
    <section id="roi" aria-labelledby="roi-h" className="border-t border-[#d9dde2] py-12">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h2 id="roi-h" className="text-[28px] font-semibold tracking-tight">What it could save your plant</h2>
          <p className="mt-1 max-w-xl text-[15px] text-[#4a525c]">Put in your own numbers. Defaults are illustrative assumptions, not results from a customer.</p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          {Object.entries(PRESETS).map(([id, p]) => (
            <button key={id} type="button" aria-pressed={preset === id} onClick={() => { setPreset(id); setV(p.v); }}
              className={`rounded-full border px-3 py-1.5 text-[13px] font-medium ${preset === id ? "border-[#14181d] bg-[#14181d] text-white" : "border-[#c9ced5] bg-white text-[#2b3138] hover:border-[#14181d]"}`}>{p.label}</button>
          ))}
          <button type="button" onClick={() => setUsd((u) => !u)} className="rounded-full border border-[#c9ced5] bg-white px-3 py-1.5 text-[13px] font-medium text-[#2b3138]">{usd ? "Show ₹" : "Show US$"}</button>
        </div>
      </div>
      <div className="mt-7 grid gap-6 lg:grid-cols-[1.25fr_1fr]">
        <div className="grid gap-x-5 gap-y-3 rounded-2xl border border-[#d9dde2] bg-white p-5 sm:grid-cols-2">
          {FIELDS.map((f) => (
            <label key={f.k} className="text-[13px] text-[#4a525c]">
              <span className="font-medium text-[#14181d]">{f.label}</span>{f.unit && <span className="text-[#6b737d]"> ({f.money ? (usd ? "US$" : "₹") : f.unit})</span>}
              {f.money && !f.unit && <span className="text-[#6b737d]"> ({usd ? "US$" : "₹"})</span>}
              <input type="number" min={0} step={f.money && usd ? Math.max(1, Math.round(f.step / INR_PER_USD)) : f.step}
                value={f.money ? Math.round(v[f.k] * k) : v[f.k]}
                onChange={(e) => set(f.k, f.money ? Number(e.target.value) / k : Number(e.target.value))}
                className="mt-1 block w-full rounded-md border border-[#c9ced5] px-2.5 py-1.5 text-[15px] tabular-nums text-[#14181d] focus:border-[#14181d] focus:outline-none" />
              <span className="mt-0.5 block text-[11.5px] text-[#8a929b]">{f.help}</span>
            </label>
          ))}
        </div>
        <div className="flex flex-col rounded-2xl bg-[#14181d] p-6 text-white">
          <p className="text-[13px] text-[#a9b1ba]">Saving a year</p>
          <p className="mt-1 text-[44px] font-semibold leading-none tracking-tight tabular-nums">{money(r.total)}</p>
          <p className="mt-3 text-[15px] text-[#d5dae0]">
            {r.total <= 0 ? "No saving with these numbers." : <>Pays back in <b className="text-white">{r.payback < 1 ? "under a month" : `${r.payback.toFixed(1)} months`}</b>, {r.multiple.toFixed(1)}× its cost.</>}
          </p>
          <dl className="mt-5 grid grid-cols-[1fr_auto] gap-x-4 gap-y-2 border-t border-white/10 pt-4 text-[14px] tabular-nums">
            <dt className="text-[#a9b1ba]">Warranty claims avoided</dt><dd className="text-right">{Math.round(r.avoidedClaims).toLocaleString("en-IN")} · {money(r.warranty)}</dd>
            <dt className="text-[#a9b1ba]">Engineer days freed</dt><dd className="text-right">{Math.round(r.days).toLocaleString("en-IN")} · {money(r.engineering)}</dd>
            <dt className="text-[#a9b1ba]">Solution cost</dt><dd className="text-right">−{money(v.price)}</dd>
            <dt className="font-semibold">Net a year</dt><dd className="text-right font-semibold">{money(r.net)}</dd>
          </dl>
          <details className="mt-auto pt-5 text-[12.5px] text-[#a9b1ba]">
            <summary className="cursor-pointer text-[#d5dae0]">How it is worked out</summary>
            <p className="mt-2">Claims a year = units × claim rate = {Math.round(r.claims).toLocaleString("en-IN")}.</p>
            <p>Claims avoided = claims × share from a process fault × share caught before shipping.</p>
            <p>Engineer days freed = investigations × days each × time saved.</p>
            <p>Payback = solution cost ÷ saving × 12 months.{usd && ` US$ at ₹${INR_PER_USD} per dollar (assumption).`}</p>
            <p className="mt-1">Brand, recall and customer-score effects are not counted.</p>
          </details>
        </div>
      </div>
    </section>
  );
}
