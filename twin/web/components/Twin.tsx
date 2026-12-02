"use client";

import { useEffect } from "react";
import Hud from "./Hud";
import Labels from "./Labels";
import Scene from "./Scene";
import { MODES, PLANTS, type Mode, type Moment, type PlantId } from "@/lib/plants";
import { useTwin } from "@/lib/store";

// Optional deep link, for example /?plant=moulding&mode=fmea&moment=1&station=press&fx=low&drift=1
function applyQuery() {
  const q = new URLSearchParams(window.location.search);
  const s = useTwin.getState();
  const fx = q.get("fx");
  if (fx === "high" || fx === "medium" || fx === "low") s.setFx(fx);
  else if (Math.min(window.innerWidth, window.innerHeight) < 700) s.setFx("medium");
  if (q.get("drift") === "1") s.setDrift(true);
  const plant = q.get("plant");
  if (plant && plant in PLANTS) s.setPlant(plant as PlantId);
  const data = PLANTS[useTwin.getState().plant];
  const mode = q.get("mode");
  if (mode && MODES.some((m) => m.id === mode)) s.setMode(mode as Mode);
  const moment = Number(q.get("moment"));
  if (q.has("moment") && [0, 1, 2].includes(moment)) s.setMoment(moment as Moment);
  const claim = q.get("claim");
  if (claim && data.data.claims.some((c) => c.id === claim)) s.setClaim(claim);
  const station = q.get("station");
  if (station && station in data.station) s.select(station);
}

export default function Twin() {
  useEffect(() => {
    applyQuery();
    // For scripted recordings and browser tests: window.__twin.getState().select("oven")
    (window as unknown as { __twin?: typeof useTwin }).__twin = useTwin;
  }, []);
  return (
    <main className="relative h-dvh w-full overflow-hidden bg-[#0a0f14] text-slate-100">
      <div className="absolute inset-x-0 top-0 bottom-[44dvh] lg:bottom-0">
        <Scene />
        <Labels />
      </div>
      <Hud />
    </main>
  );
}
