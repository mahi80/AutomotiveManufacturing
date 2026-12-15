"use client";

import { LEVEL_COLOR, levelFor, tagLine, type Plant } from "@/lib/plants";
import { bindLabel } from "@/lib/labels";
import { useClaim, usePlant, useTwin } from "@/lib/store";

function StationTag({ plant, id }: { plant: Plant; id: string }) {
  const s = plant.station[id], spot = plant.spots[id];
  const mode = useTwin((st) => st.mode);
  const moment = useTwin((st) => st.moment);
  const agentStep = useTwin((st) => st.agentStep);
  const selected = useTwin((st) => st.selected === id);
  const select = useTwin((st) => st.select);
  const claim = useClaim();
  const live = useTwin((st) => st.liveTags);
  const level = levelFor(plant, id, mode, moment, claim, agentStep, live);
  const line = tagLine(plant, id, mode, moment, claim, agentStep, live);
  return (
    <button
      ref={bindLabel(`${plant.id}/${id}`, [spot.x + (spot.tagX ?? 0), spot.tagY, spot.z + (spot.tagZ ?? 0)])}
      type="button"
      onClick={() => select(id)}
      className={`twin-tag${selected ? " is-selected" : ""}`}
      style={line ? { borderColor: LEVEL_COLOR[level] } : undefined}
      aria-label={`Open ${s.name}`}
    >
      <span>{s.tag ?? s.name}</span>
      {line ? <span className="twin-tag-line" style={{ color: LEVEL_COLOR[level] }}>{line}</span> : null}
    </button>
  );
}

// The note beside the lots or scrap bins that the story points at.
function MarkNote({ plant }: { plant: Plant }) {
  const moment = useTwin((s) => s.moment);
  const mode = useTwin((s) => s.mode);
  const agentStep = useTwin((s) => s.agentStep);
  const spot = plant.marks[moment], info = plant.data.marks[moment];
  if (!spot || !info) return null;
  const held = moment === 2 && (mode === "capa" || (mode === "agent" && agentStep >= plant.data.agent.steps.length - 1));
  const scrap = plant.id === "moulding" && moment === 1;
  const color = held ? LEVEL_COLOR.info : scrap ? LEVEL_COLOR.bad : LEVEL_COLOR.warn;
  return (
    <div key={moment} ref={bindLabel(`${plant.id}/mark`, spot.note)} className="twin-note" style={{ borderColor: color, color }}>
      {held && info.held ? info.held : info.text}
    </div>
  );
}

export default function Labels() {
  const plant = usePlant();
  return (
    // isolate keeps the labels' own stacking order below the panels and the top bar
    <div className="pointer-events-none absolute inset-0 isolate z-10 overflow-hidden">
      {plant.data.stations.map((s) => <StationTag key={`${plant.id}/${s.id}`} plant={plant} id={s.id} />)}
      <MarkNote key={plant.id} plant={plant} />
    </div>
  );
}
