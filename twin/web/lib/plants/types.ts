// The shape of a plant snapshot. twin/sim writes one JSON file per plant in
// this shape (python -m sim.export), and the same content is served by its API.

export type PlantId = "fasteners" | "moulding" | "tablets" | "steel" | "car" | "tractor" | "backhoe";
export type Mode = "feed" | "live" | "yield" | "fmea" | "capa" | "warranty" | "agent";
export type Moment = 0 | 1 | 2;
export type Level = "ok" | "warn" | "bad" | "info" | "none";
export type Tone = "warn" | "bad" | "info";
export type Tri<T> = [T, T, T];
export type V3 = [number, number, number];

export interface Table { title?: string; cols: string[]; rows: string[][]; badCol?: number; bad?: [number, number][] }
export interface Note { tone: Tone; text: string }
export interface Tag { level: Level; text: string }
export interface Pareto { title: string; items: { name: string; pct: number }[] }
export interface Trend { title: string; unit: string; lo: number | null; hi: number | null; points: { x: string; y: number; bad: boolean }[] }
export interface Fmea { mode: string; effect: string; cause: string; control: string; s: number; o: Tri<number>; d: number }

export interface StationData {
  id: string;
  name: string;
  tag?: string; // a shorter name for the label in the 3D scene, when the full name is long
  kind?: string; // which placeholder machine to draw, for plants built on the shared line engine
  shop?: string; // the shop the station belongs to (stamping, body, paint...)
  system: string;
  facts: Tri<[string, string][]>;
  records: Tri<Table>;
  alert: Tri<Note | null>;
  fpy: Tri<number | null>;
  scrap: Tri<number | null>;
  copq: Tri<number>; // rupees, thousand a day
  paretos: Tri<Pareto[]>;
  trend: Tri<Trend | null>;
  fmea: Fmea;
  rule: string;
  ruleState: Tri<Tag>;
  live: Tri<Tag | null>;
}

export interface TraceStop { station: string; when: string; note: string; flag?: "bad" | "warn" }
export interface Claim { id: string; lot: string; title: string; detail: string; cause: string; stops: TraceStop[] }
export type Verdict = "clue" | "clear" | "found" | "confirm" | "held";
export interface AgentStep { station: string; system: string; verdict: Verdict; chip: string; text: string; keepTag?: boolean }
export interface VisionSample { lot: string; defect: string; conf: number; zone: string }

export interface Snapshot {
  plant: PlantId;
  name: string;
  product: string;
  seed: number;
  moments: Tri<{ clock: string; name: string; night: boolean }>;
  stations: StationData[];
  yieldBands: [number, number];
  yieldWindow: string;
  live: Tri<{ title: string; tone: Tone | null; text: string }>;
  yieldView: Tri<{ notes: Note[] }>;
  fmeaView: Tri<{ notes: Note[] }>;
  capaView: Tri<{ title: string; notes: Note[]; table: Table | null; open: string | null }>;
  capa: { id: string; station: string; title: string; complaint: string; steps: { name: string; status: string; text: string }[]; containment: Table };
  claims: Claim[];
  agent: { intro: string; note: string; steps: AgentStep[]; score: { what: string; note: string; got: number; of: number }[] };
  vision: { station: string; part: "bolt" | "cover"; samples: VisionSample[] } | null; // null: this plant has no camera station yet
  marks: Tri<{ text: string; held: string | null; count: number } | null>;
}

// Where things stand on the floor. This part is hand-made for each plant.
// tagX and tagZ move a station's label off the point where it meets the belt, for a machine that stands to one side of it.
export interface Spot { x: number; z: number; tagY: number; tagX?: number; tagZ?: number; beacon: V3; offPath?: boolean; el?: number }
export interface MarkSpot { at: (i: number) => V3; note: V3; zone: { cx: number; cz: number; w: number; d: number } }

/** The path the conveyor follows. "loop": the older two-row U; "snake": three or more rows joined by U-turns. */
export interface Track {
  kind: "loop" | "snake";
  len: number;
  at: (d: number) => V3; // x, z and heading at a distance along the path
  rows: { x0: number; x1: number; z: number }[];
  turns: { cx: number; cz: number; r: number; side: 1 | -1 }[];
  bounds: { x0: number; x1: number; z0: number; z1: number };
  overview: { target: V3; need: number; needTall: number };
  shops: { name: string; x0: number; x1: number; z: number }[];
}

export interface Plant {
  id: PlantId; // the kind of plant: decides machines, carriers and colours
  key: string; // the plant itself: the id for a demo plant, or the id of a plant a workspace built
  track: Track;
  label: string;
  data: Snapshot;
  station: Record<string, StationData>;
  spots: Record<string, Spot>;
  beltFrom: number; // distance along the path where the conveyor starts
  hideAfter: { moment: Moment; d: number } | null; // carriers are hidden past this point at this moment
  rejectAt: number | null; // carriers marked as rejects leave the belt here
  nightView: { target: V3; az: number; el?: number; need?: number }; // need: floor width the view must show
  nightLights: V3[]; // work lights that stay on at night
  marks: Tri<MarkSpot | null>;
  unit: string; // what one load of product is called here: "lot" or "batch"
  traceLabel: string; // this plant's name for the view that follows a failed lot back
  trigger: string; // what starts an investigation here
  fmeaNote: string; // how this industry treats the risk number
  carrier: { count: number; size: V3; y: number; color: string; metal: number; rough: number; shape?: "box" | "coil" | "car" | "tractor" | "backhoe" }; // what rides the belt
  feed?: boolean; // the investigation service's live feed (SAP + Ignition demo data) is wired to this plant
  blurb: { flow: string; fault: string; systems: string; accent: string }; // the plant's block on the home screen
}
