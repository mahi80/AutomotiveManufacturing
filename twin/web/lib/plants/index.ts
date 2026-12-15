import fastenersJson from "./data/fasteners.json";
import mouldingJson from "./data/moulding.json";
import tabletsJson from "./data/tablets.json";
import steelJson from "./data/steel.json";
import carJson from "./data/car.json";
import type { Claim, Level, Mode, Moment, Plant, PlantId, Snapshot, Spot, StationData, V3 } from "./types";

export * from "./types";

export const MODES: { id: Mode; label: string }[] = [
  { id: "feed", label: "Live feed" },
  { id: "live", label: "Live" },
  { id: "yield", label: "Yield and scrap" },
  { id: "fmea", label: "FMEA risk" },
  { id: "capa", label: "Deviations and CAPA" },
  { id: "warranty", label: "Warranty trace" },
  { id: "agent", label: "AI investigation" },
];

export const modeLabel = (p: Plant, m: { id: Mode; label: string }) => (m.id === "warranty" ? p.traceLabel : m.label);

export const LEVEL_COLOR: Record<Level, string> = {
  ok: "#34d399",
  warn: "#f59e0b",
  bad: "#ef4444",
  info: "#38bdf8",
  none: "#64748b",
};

// The floor path every plant shares: row 1 (+x), a half circle, row 2 (-x).
// SX spreads the stations apart along each row, so their labels have room; the layouts below are written at SX = 1.
export const SX = 1.32;
const R = 5, ROW1 = 25 * SX, ARC = Math.PI * R, ROW2 = 23 * SX, X0 = 12.5 * SX;
export const PATH_LEN = ROW1 + ARC + ROW2;
export function pathAt(d: number): V3 {
  if (d < ROW1) return [-X0 + d, -5, 0];
  if (d < ROW1 + ARC) { const a = (d - ROW1) / R; return [X0 + R * Math.sin(a), -R * Math.cos(a), -a]; }
  return [X0 - (d - ROW1 - ARC), 5, -Math.PI];
}
export const spotDistance = (s: Spot) => (s.z < 0 ? s.x + X0 : ROW1 + ARC + (X0 - s.x));
/** A distance along the unstretched path, moved onto the stretched one. */
const dmap = (d: number) => (d < 25 ? d * SX : d < 25 + ARC ? ROW1 + (d - 25) : ROW1 + ARC + (d - 25 - ARC) * SX);
const sx = (v: V3): V3 => [v[0] * SX, v[1], v[2]];

function build(id: PlantId, label: string, json: unknown, raw: Omit<Plant, "id" | "label" | "data" | "station">): Plant {
  const data = json as Snapshot;
  const rest: typeof raw = {
    ...raw,
    spots: Object.fromEntries(Object.entries(raw.spots).map(([k, v]) => [k, { ...v, x: v.x * SX }])),
    beltFrom: dmap(raw.beltFrom),
    hideAfter: raw.hideAfter ? { ...raw.hideAfter, d: dmap(raw.hideAfter.d) } : null,
    rejectAt: raw.rejectAt === null ? null : dmap(raw.rejectAt),
    nightView: { ...raw.nightView, target: sx(raw.nightView.target) },
    nightLights: raw.nightLights.map(sx),
    marks: raw.marks.map((m) => {
      if (!m) return null;
      const shift = m.zone.cx * (SX - 1);
      return { at: (i: number) => { const v = m.at(i); return [v[0] + shift, v[1], v[2]] as V3; }, note: [m.note[0] + shift, m.note[1], m.note[2]] as V3, zone: { ...m.zone, cx: m.zone.cx + shift } };
    }) as typeof raw.marks,
  };
  const station = Object.fromEntries(data.stations.map((s) => [s.id, s])) as Record<string, StationData>;
  for (const s of data.stations) if (!rest.spots[s.id]) throw new Error(`${id}: no floor position for station "${s.id}"`);
  return { id, label, data, station, ...rest };
}

const hold = (n: number): V3 => [-8.4 + 0.9 * n, 0.25, 8.3];

export const PLANTS: Record<PlantId, Plant> = {
  fasteners: build("fasteners", "Fasteners", fastenersJson, {
    spots: {
      wire: { x: -10.5, z: -5, tagY: 3.6, beacon: [-2.0, 3.35, 0.7] },
      heading: { x: -3.5, z: -5, tagY: 4.2, beacon: [1.15, 4.45, 1.4] },
      rolling: { x: 3.5, z: -5, tagY: 3.5, beacon: [1.0, 3.45, 1.6] },
      furnace: { x: 10, z: -5, tagY: 4.6, beacon: [2.2, 3.7, 1.1] },
      plating: { x: 10.2, z: 5, tagY: 4.4, beacon: [2.95, 4.3, 2.45] },
      oven: { x: 3.5, z: 5, tagY: 4.0, beacon: [1.9, 3.7, -1.1] },
      inspect: { x: -3.5, z: 5, tagY: 3.7, beacon: [0.95, 3.6, -1.05] },
      dispatch: { x: -10.5, z: 5, tagY: 3.4, beacon: [-0.25, 2.3, 0] },
    },
    beltFrom: 0,
    hideAfter: { moment: 1, d: 45.2 }, // nothing leaves plating while the oven is down
    rejectAt: null,
    nightView: { target: [5.3, 0.8, 3.4], az: -122 },
    nightLights: [[6.5, 7, 1.4]],
    marks: [
      null,
      { at: (i) => [5.65 + 0.9 * (i % 4), 0.25, 2.2 + 0.8 * Math.floor(i / 4)], note: [7, 1.9, 2.6], zone: { cx: 7, cz: 2.6, w: 4.2, d: 2.1 } },
      { at: hold, note: [-7.5, 1.7, 8.3], zone: { cx: -7.5, cz: 8.3, w: 3.6, d: 1.6 } },
    ],
    unit: "lot", traceLabel: "Warranty trace", trigger: "the complaint",
    fmeaNote: "Many customers now use AIAG-VDA action priority in place of the risk number. It can be added per customer.",
    carrier: { count: 22, size: [0.95, 0.5, 0.7], y: 1.06, color: "#2f79b3", metal: 0.5, rough: 0.38 },
    feed: true,
    blurb: { flow: "Wire coil → cold heading → thread rolling → heat treatment → plating → baking → inspection → dispatch",
      fault: "Baking oven heater fails at night: plated bolts wait too long and crack after tightening", systems: "SAP QM · PP · MM · SD, Ignition tags, live AI feed and assistant", accent: "#38bdf8" },
  }),
  moulding: build("moulding", "Injection moulding", mouldingJson, {
    spots: {
      resin: { x: -10.5, z: -5, tagY: 3.5, beacon: [2.0, 2.45, 0.9] },
      dryer: { x: -5.2, z: -5, tagY: 4.9, beacon: [1.5, 2.65, 0.45] },
      press: { x: 2.0, z: -5, tagY: 5.3, tagX: -1.9, beacon: [-0.12, 4.6, 0.83] },
      camera: { x: 9.6, z: -5, tagY: 3.7, beacon: [0.95, 3.6, 1.05] },
      assembly: { x: 10.2, z: 5, tagY: 4.8, beacon: [0, 4.3, -0.9] },
      inspect: { x: 3.2, z: 5, tagY: 3.6, beacon: [1.6, 3.45, 2.15] },
      dispatch: { x: -10.5, z: 5, tagY: 3.4, beacon: [-0.25, 2.3, 0] },
      toolroom: { x: 10.2, z: -9.6, tagY: 4.6, beacon: [1.05, 4.1, 0], offPath: true, el: 44 },
    },
    beltFrom: 19.5, // the belt starts where the robot puts covers down
    hideAfter: null,
    rejectAt: 22.5, // the camera's reject chute
    nightView: { target: [5.2, 0.8, -6.0], az: -12, el: 50, need: 18 },
    nightLights: [[8.6, 6.5, -2.6], [1.6, 7, -2.2]],
    marks: [
      null,
      { at: (i) => [7.7 + 0.9 * (i % 3), 0.25, -3.2 + 0.72 * Math.floor(i / 3)], note: [8.6, 1.15, -1.9], zone: { cx: 8.6, cz: -2.85, w: 3.3, d: 1.75 } },
      { at: hold, note: [-6.6, 1.7, 8.3], zone: { cx: -6.6, cz: 8.3, w: 5.4, d: 1.6 } },
    ],
    unit: "lot", traceLabel: "Warranty trace", trigger: "the complaint",
    fmeaNote: "Many customers now use AIAG-VDA action priority in place of the risk number. It can be added per customer.",
    carrier: { count: 30, size: [0.62, 0.07, 0.36], y: 0.845, color: "#7f8a96", metal: 0.1, rough: 0.6 },
    blurb: { flow: "Resin → dryer → injection press → camera → assembly → inspection → dispatch",
      fault: "Short shots on one cavity; night settings add flash; clip towers fail where the camera cannot see", systems: "SAP QM · PP, press tags, vision camera", accent: "#a78bfa" },
  }),
  tablets: build("tablets", "Tablets", tabletsJson, {
    // Label heights and offsets were chosen so that no two labels overlap in the opening view, on a desktop or a phone.
    spots: {
      dispensing: { x: -10.5, z: -5, tagY: 3.4, beacon: [0, 3.05, -1.2] },
      granulation: { x: -3.5, z: -5, tagY: 4.3, tagX: -1.2, beacon: [0.55, 2.75, -2.3] },
      drying: { x: 3.5, z: -5, tagY: 4.2, tagX: -1.0, beacon: [-1.8, 1.4, -2.5] },
      blending: { x: 10, z: -5, tagY: 3.5, tagX: 0.4, beacon: [1.25, 2.5, -2.4] },
      compression: { x: 10.2, z: 5, tagY: 5.2, tagX: -0.4, tagZ: 2.2, beacon: [-0.8, 2.78, 3.0] },
      coating: { x: 4.2, z: 5, tagY: 4.4, tagZ: 2.4, beacon: [-0.9, 2.7, 3.0] },
      packing: { x: -2.8, z: 5, tagY: 3.2, tagZ: 2.5, beacon: [-0.8, 2.2, 2.1] },
      // The laboratory stands off the line, beside the aisle: samples go to it, batches do not.
      qc: { x: 1.0, z: 1.4, tagY: 2.7, beacon: [-1.25, 2.25, -0.35], offPath: true, el: 34 },
      warehouse: { x: -10.2, z: 5, tagY: 4.7, tagX: 1.2, tagZ: 2.2, beacon: [-0.6, 3.2, 1.7] },
    },
    beltFrom: 0,
    hideAfter: null,
    rejectAt: null,
    nightView: { target: [-3.4, 0.8, -6.0], az: 14, el: 50, need: 18 },
    nightLights: [[-3.6, 6.5, -2.4]],
    marks: [
      null,
      { at: (i) => [-4.85 + 0.9 * (i % 4), 0.33, -3.45 + 0.9 * Math.floor(i / 4)], note: [-3.5, 1.5, -3.45], zone: { cx: -3.5, cz: -3.45, w: 4.2, d: 1.5 } },
      { at: (i) => [-8.3 + 0.9 * i, 0.33, 9.4], note: [-7.4, 1.25, 9.4], zone: { cx: -7.4, cz: 9.4, w: 3.6, d: 1.6 } },
    ],
    unit: "batch", traceLabel: "Batch trace", trigger: "the failed result",
    fmeaNote: "In pharma this view sits under ICH Q9(R1), quality risk management. Its 2023 revision asks plants to limit subjectivity in risk scores by using their own data.",
    carrier: { count: 16, size: [0.78, 0.66, 0.78], y: 1.14, color: "#c6ced6", metal: 0.45, rough: 0.4 },
    blurb: { flow: "Dispensing → granulation → drying → blending → compression → coating → packing → QC release",
      fault: "Granulator timer fails: hand-timed kneading makes dense granules that fail dissolution", systems: "SAP QM batch records, LIMS, equipment tags", accent: "#34d399" },
  }),
  steel: build("steel", "Stainless steel", steelJson, {
    spots: {
      melt: { x: -10.5, z: -5, tagY: 5.4, beacon: [-1.2, 5.1, -2.3] },
      caster: { x: -3.5, z: -5, tagY: 4.8, tagX: -1.4, beacon: [-1.6, 4.4, -0.2] },
      hotmill: { x: 3.5, z: -5, tagY: 4.2, beacon: [-1.0, 3.75, 0] },
      hapl: { x: 10, z: -5, tagY: 3.7, beacon: [-0.6, 2.85, 0] },
      crm: { x: 10.2, z: 5, tagY: 4.6, beacon: [0, 4.1, 0] },
      cal: { x: 3.5, z: 5, tagY: 4.0, beacon: [0, 3.55, 0.55] },
      inspect: { x: -3.5, z: 5, tagY: 3.6, beacon: [0, 2.95, 0] },
      dispatch: { x: -10.5, z: 5, tagY: 4.7, beacon: [-0.3, 4.4, 2.4] },
    },
    beltFrom: 18, // coils start at the hot mill's coiler
    hideAfter: null,
    rejectAt: null,
    nightView: { target: [3.0, 0.8, 6.6], az: -18, el: 36, need: 15 },
    nightLights: [[3.5, 7, 1.4]],
    marks: [
      null,
      { at: (i) => [0.3 + 0.95 * (i % 5), 0.45, 7.4 + 0.85 * Math.floor(i / 5)], note: [2.2, 1.6, 8.25], zone: { cx: 2.2, cz: 8.25, w: 5.2, d: 2.6 } },
      { at: (i) => [-8.4 + 1.0 * i, 0.45, 8.3], note: [-7.4, 1.7, 8.3], zone: { cx: -7.4, cz: 8.3, w: 3.6, d: 1.6 } },
    ],
    unit: "coil", traceLabel: "Coil trace", trigger: "the customer rejection",
    fmeaNote: "Steel customers in automotive often ask for AIAG-VDA action priority in place of the risk number. It can be added per customer.",
    carrier: { count: 14, size: [0.9, 0.9, 0.62], y: 1.26, color: "#c9d1d9", metal: 0.95, rough: 0.18, shape: "coil" },
    blurb: { flow: "Melt shop → continuous caster → hot strip mill → anneal & pickle → cold rolling → cold annealing → testing → coil dispatch",
      fault: "Annealing burner trips at night: coils ship under-annealed and crack in deep drawing", systems: "SAP QM · PP · MM (heat → slab → coil genealogy), furnace tags, lab", accent: "#f59e0b" },
  }),
  car: build("car", "Car assembly", carJson, {
    spots: {
      parts: { x: -10.5, z: -5, tagY: 3.4, beacon: [2.4, 1.9, 1.2] },
      press: { x: -3.5, z: -5, tagY: 4.6, beacon: [0.7, 4.0, -0.6] },
      body: { x: 3.5, z: -5, tagY: 3.6, beacon: [0, 2.7, 0] },
      respot: { x: 10, z: -5, tagY: 3.4, tagX: -0.6, beacon: [1.8, 2.1, -2.05] },
      paint: { x: 10.2, z: 5, tagY: 4.0, beacon: [0, 3.25, 0] },
      assembly: { x: 3.5, z: 5, tagY: 4.4, beacon: [0, 3.65, 0] },
      inspect: { x: -3.5, z: 5, tagY: 3.6, beacon: [0, 2.95, 0] },
      ship: { x: -10.5, z: 5, tagY: 3.8, beacon: [-3.6, 3.0, -1.6] },
    },
    beltFrom: 13, // bodies start at the framing line
    hideAfter: null,
    rejectAt: null,
    nightView: { target: [9.2, 0.8, -3.2], az: -28, el: 38, need: 15 },
    nightLights: [[10, 7, -1.4]],
    marks: [
      null,
      { at: (i) => [6.2 + 1.8 * (i % 3), 0.21, -1.6 + 1.1 * Math.floor(i / 3)], note: [8.0, 1.4, -1.1], zone: { cx: 8.0, cz: -1.05, w: 5.6, d: 2.4 } },
      { at: (i) => [-8.4 + 1.8 * i, 0.21, 8.3], note: [-7.4, 1.7, 8.3], zone: { cx: -7.4, cz: 8.3, w: 3.6, d: 1.6 } },
    ],
    unit: "batch", traceLabel: "Vehicle trace", trigger: "the dealer complaint",
    fmeaNote: "Car makers and their suppliers use AIAG-VDA FMEA with action priority; the risk number is shown here for comparison.",
    carrier: { count: 16, size: [1.6, 0.42, 0.76], y: 0.81, color: "#b9c2cb", metal: 0.85, rough: 0.35, shape: "car" },
    blurb: { flow: "Supplier parts → press shop → body welding (about 4,000 welds) → added welds & closures → paint → trim & final assembly → final inspection → yard",
      fault: "Robot's tip dresser jams at night: rear-floor welds come out undersize and creak at dealers", systems: "SAP PP · QM · SD (VIN genealogy), weld controller tags via Ignition", accent: "#ef4444" },
  }),
};
export const PLANT_LIST: Plant[] = [PLANTS.steel, PLANTS.car, PLANTS.moulding, PLANTS.fasteners, PLANTS.tablets];

/** Views this plant offers: the live feed only where the investigation service has its data. */
export const modesFor = (p: Plant) => MODES.filter((m) => m.id !== "feed" || p.feed);

export const rpn = (s: StationData, m: Moment) => s.fmea.s * s.fmea.o[m] * s.fmea.d;

// What each station's beacon, floor ring and tag show in the current view.
/** Live-feed tags, from the investigation service's issue detection: station id -> level and text. */
export type LiveTags = Record<string, { level: Level; text: string }>;

export function levelFor(p: Plant, id: string, mode: Mode, moment: Moment, claim: Claim | null, agentStep: number, live?: LiveTags): Level {
  const s = p.station[id];
  if (!s) return "none";
  if (mode === "feed") return live?.[id]?.level ?? "ok";
  if (mode === "live") return s.live[moment]?.level ?? "ok";
  if (mode === "yield") {
    const fpy = s.fpy[moment];
    if (fpy == null) return "none";
    return fpy >= p.data.yieldBands[0] ? "ok" : fpy >= p.data.yieldBands[1] ? "warn" : "bad";
  }
  if (mode === "fmea") { const r = rpn(s, moment); return r >= 200 ? "bad" : r >= 100 ? "warn" : "ok"; }
  if (mode === "capa") {
    if (moment === 2 && p.data.capa.station === id) return "bad";
    const state = s.ruleState[moment];
    return state.level === "ok" ? "none" : state.level;
  }
  if (mode === "warranty") {
    const stop = claim?.stops.find((t) => t.station === id);
    if (!stop) return "none";
    return stop.flag === "bad" ? "bad" : stop.flag === "warn" ? "warn" : "info";
  }
  const steps = p.data.agent.steps;
  if (agentStep < 0) return "none";
  let level: Level = "none";
  for (let i = 0; i <= agentStep && i < steps.length; i++) {
    const st = steps[i];
    if (st.station !== id || st.keepTag) continue;
    level = st.verdict === "clear" ? "ok" : st.verdict === "clue" ? "warn" : "bad";
  }
  if (steps[Math.min(agentStep, steps.length - 1)].station === id && level === "none") level = "info";
  return level;
}

export function tagLine(p: Plant, id: string, mode: Mode, moment: Moment, claim: Claim | null, agentStep: number, live?: LiveTags): string {
  const s = p.station[id];
  if (!s) return "";
  if (mode === "feed") return live?.[id]?.text ?? "";
  if (mode === "live") return s.live[moment]?.text ?? "";
  if (mode === "yield") {
    const fpy = s.fpy[moment], scrap = s.scrap[moment];
    return fpy == null || scrap == null ? "" : `Yield ${fpy.toFixed(1)}% · scrap ${scrap.toFixed(1)}%`;
  }
  if (mode === "fmea") return `Risk ${rpn(s, moment)}`;
  if (mode === "capa") {
    if (moment === 2 && p.data.capa.station === id) return p.data.capa.id;
    const state = s.ruleState[moment];
    return state.level === "ok" ? "" : state.text;
  }
  if (mode === "warranty") { const stop = claim?.stops.find((t) => t.station === id); return stop?.flag ? (stop.flag === "bad" ? "Cause found here" : "Could not detect it") : ""; }
  const lv = levelFor(p, id, mode, moment, claim, agentStep);
  return lv === "ok" ? "Ruled out" : lv === "warn" ? "Clue" : lv === "bad" ? "Cause found" : lv === "info" ? "Checking" : "";
}
