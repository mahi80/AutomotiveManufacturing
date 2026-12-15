import * as THREE from "three";

/** Light theme colour for a mark: strong marks keep their colour, faint ones fade into the grey floor. */
const BG = new THREE.Color("#e8ecf1");
export const tint = (hex: string, k: number) => (k >= 1 ? new THREE.Color(hex) : new THREE.Color(hex).lerp(BG, Math.min(0.85, 1 - k)));

// The architecture view: what sits where, what flows between, and the story a CIO is walked through.
// Positions are on the floor (x across, z towards the viewer); layers run left to right.

export type Kind = "sap" | "plc" | "lab" | "model" | "ai" | "people";
export const KIND_COLOR: Record<Kind, string> = {
  sap: "#0284c7", plc: "#d97706", lab: "#059669", model: "#7c3aed", ai: "#db2777", people: "#475569",
};

export type Shape = "db" | "tower" | "screen" | "sheets" | "gate" | "cylinder" | "graph" | "brain" | "shield" | "plant" | "check" | "bubble";

export interface ArchNode {
  id: string; layer: number; x: number; z: number; shape: Shape; kind: Kind;
  title: string; sub: string;
  what: string; data: string[]; how: string; safe: string;
}
export interface ArchLink { from: string; to: string; kind: Kind; label: string; dashed?: boolean }

export const LAYERS = [
  { x: -17, title: "Your systems", note: "Unchanged. We only read." },
  { x: -8.5, title: "Read-only connectors", note: "Standard, vendor-supported" },
  { x: 0, title: "One plant model", note: "Same words for every plant" },
  { x: 8.5, title: "AI investigator", note: "Every claim cites a record" },
  { x: 17, title: "People and screens", note: "A person approves" },
];

export const NODES: ArchNode[] = [
  { id: "sap", layer: 0, x: -17, z: -6, shape: "db", kind: "sap", title: "SAP S/4HANA or ECC", sub: "Quality, production, stock, delivery",
    what: "The system of record for quality notifications, inspection lots, production orders, goods movements and deliveries.",
    data: ["QM notifications and causes (QMEL, QMUR)", "Inspection lots and results (QALS, QAVE)", "Production orders and confirmations (AFPO, AFRU)", "Goods movements, batch genealogy (MSEG)", "Deliveries to customers (LIKP, LIPS)"],
    how: "A read-only SAP user calls released OData services or CDS views. Where those are missing, read-only RFC. Never direct database access.",
    safe: "Read-only role. No writes, no custom code in SAP. Your SAP team approves the role." },
  { id: "ignition", layer: 0, x: -17, z: -1.5, shape: "tower", kind: "plc", title: "Ignition SCADA", sub: "PLC tags, historian, alarms",
    what: "Ignition already collects machine values from the PLCs on the line and keeps their history.",
    data: ["Temperatures, speeds, pressures, counts", "Alarms and acknowledgements", "Tag history for any time window"],
    how: "Subscribe to tag changes over MQTT Sparkplug B, or read the Tag Historian through Ignition's web API.",
    safe: "Subscribe only. Nothing is written to a tag or a PLC." },
  { id: "mes", layer: 0, x: -17, z: 3, shape: "screen", kind: "lab", title: "MES, LIMS, QMS", sub: "Line records, lab results",
    what: "Line records, lab tests and quality documents that sit outside SAP.",
    data: ["Lab results (hardness, tensile, dissolution)", "Line records and shift logs", "Existing CAPAs and 8Ds"],
    how: "Their database views or REST APIs, read-only. A file export on day one if that is quicker.",
    safe: "Read-only account per system." },
  { id: "files", layer: 0, x: -17, z: 7.2, shape: "sheets", kind: "lab", title: "Spreadsheets and exports", sub: "Day-one start",
    what: "Most plants keep some quality data in spreadsheets. We take those as they are to start in week one.",
    data: ["Complaint logs", "Supplier certificates", "Inspection sheets"],
    how: "A shared folder or upload. Columns are mapped once to the plant model.",
    safe: "Files stay in your cloud tenant." },

  { id: "odata", layer: 1, x: -8.5, z: -6, shape: "gate", kind: "sap", title: "SAP connector", sub: "OData / CDS, read-only",
    what: "Pulls new and changed SAP records every few minutes.",
    data: ["Only the tables in the quality pack", "Changed records since the last pull"],
    how: "Delta pulls by change date. A discovery scan lists which tables and fields hold data in your system, so custom Z-fields are found, not guessed.",
    safe: "Runs in your network or your cloud. Credentials in your key vault." },
  { id: "mqtt", layer: 1, x: -8.5, z: -1.5, shape: "gate", kind: "plc", title: "Ignition connector", sub: "MQTT Sparkplug B, historian",
    what: "Receives machine values as they change and fetches history when an investigation needs it.",
    data: ["Tag values with time stamps", "Alarm events"],
    how: "Standard Sparkplug B subscription. Tags are mapped to stations once, in a plant config file.",
    safe: "Subscribe-only client. Ignition's own security stays in charge." },
  { id: "drop", layer: 1, x: -8.5, z: 5, shape: "gate", kind: "lab", title: "Lab and file connector", sub: "Views, APIs, file drop",
    what: "Brings lab results, line records and spreadsheets in on a schedule.",
    data: ["Results per lot or coil", "Records per shift"],
    how: "Scheduled reads or a watched folder.",
    safe: "Read-only." },

  { id: "staging", layer: 2, x: 0, z: -3.5, shape: "cylinder", kind: "model", title: "Plant data store", sub: "Lots, stations, readings, complaints",
    what: "One clean copy of the records an investigation needs, with SAP and Ignition joined by lot and time.",
    data: ["Lot and coil genealogy: heat → slab → coil → delivery", "Readings per station and time", "Complaints and inspection results"],
    how: "Runs in your cloud (Azure, AWS or on premises). Postgres or DuckDB.",
    safe: "Your tenant, your keys. Kept as long as your policy says." },
  { id: "onto", layer: 2, x: 0, z: 3.5, shape: "graph", kind: "model", title: "Plant ontology + Ontop", sub: "One vocabulary, a virtual graph",
    what: "A plant model in plain terms (Lot, Station, Reading, Complaint, Cause) mapped onto the data, so the AI asks in one language for every plant.",
    data: ["R2RML mappings from tables to the model", "Rules from your control plan, e.g. strip temperature 1,040 to 1,100 °C"],
    how: "Ontop serves the model as a virtual graph over the data store: no second copy. The AI asks in SPARQL or SQL.",
    safe: "The mappings are files your team can read and review." },

  { id: "agent", layer: 3, x: 8.5, z: -3.5, shape: "brain", kind: "ai", title: "Investigation agent", sub: "LangGraph hypothesis loop",
    what: "Works like a quality engineer: frames the problem, lists possible causes, tests each against records, confirms one, scopes affected lots and drafts the 8D.",
    data: ["Hypotheses and their tests", "Affected lots: held or shipped", "Draft 8D and CAPA"],
    how: "A LangGraph workflow. The language model can be Azure OpenAI, Claude or a model you host. Trained on simulated plants, where the true cause is known.",
    safe: "Stops before anything is sent: a person must approve." },
  { id: "guard", layer: 3, x: 8.5, z: 3.5, shape: "shield", kind: "ai", title: "Query check + evidence ledger", sub: "Read-only, cited, verified",
    what: "Every query is checked before it runs, and every sentence in a report must point to a record that a separate checker re-reads.",
    data: ["Each claim with its record ID", "Rejected queries and why"],
    how: "Queries are parsed and only allowed tables are read. A deterministic checker, not the language model, verifies the citations.",
    safe: "No query can change data. A claim without a record is removed." },

  { id: "twin", layer: 4, x: 17, z: -6, shape: "plant", kind: "people", title: "3D digital twin", sub: "Issue pop-ups on the line",
    what: "The plant in 3D. A station turns red when an issue is found; click it to see the evidence.",
    data: ["Issues by station", "Cause, lots held and shipped"],
    how: "A web page behind your sign-in (Google or Microsoft).",
    safe: "Only people you approve can sign in." },
  { id: "eng", layer: 4, x: 17, z: -0.5, shape: "check", kind: "people", title: "Quality engineer", sub: "Approves the 8D",
    what: "Reads the draft, checks the sources, edits and approves. The approval is logged.",
    data: ["Approved 8D and CAPA", "Who approved and when"],
    how: "In the twin or the case page.",
    safe: "Nothing reaches a customer or SAP without this step." },
  { id: "chat", layer: 4, x: 17, z: 5, shape: "bubble", kind: "people", title: "Plant assistant", sub: "Questions in plain words",
    what: "Ask \"what was coil C-2367 made from?\" or \"show furnace breaches last night\" and get an answer with its sources.",
    data: ["Answers with record IDs"],
    how: "Same read-only tools as the agent.",
    safe: "Answers only from your records." },
];

export const LINKS: ArchLink[] = [
  { from: "sap", to: "odata", kind: "sap", label: "Complaints, lots, orders, goods movements" },
  { from: "ignition", to: "mqtt", kind: "plc", label: "Machine values every second, alarms" },
  { from: "mes", to: "drop", kind: "lab", label: "Lab results, line records" },
  { from: "files", to: "drop", kind: "lab", label: "Spreadsheets" },
  { from: "odata", to: "staging", kind: "sap", label: "Changed SAP records" },
  { from: "mqtt", to: "staging", kind: "plc", label: "Readings by station and time" },
  { from: "drop", to: "staging", kind: "lab", label: "Results by lot" },
  { from: "staging", to: "onto", kind: "model", label: "Mapped to the plant model" },
  { from: "onto", to: "agent", kind: "model", label: "Answers to SPARQL and SQL questions" },
  { from: "agent", to: "guard", kind: "ai", label: "Queries and claims to check" },
  { from: "guard", to: "onto", kind: "ai", label: "Only checked, read-only queries" },
  { from: "agent", to: "twin", kind: "ai", label: "Issue, cause, affected lots" },
  { from: "agent", to: "eng", kind: "ai", label: "Draft 8D with sources" },
  { from: "guard", to: "chat", kind: "ai", label: "Answers with record IDs" },
  { from: "eng", to: "sap", kind: "people", label: "Optional, after approval: CAPA as a QM notification", dashed: true },
];

export interface StoryStep { title: string; text: string; nodes: string[]; links: [string, string][] }
export const STORY: StoryStep[] = [
  { title: "A customer complaint arrives", text: "Customer A reports cracked blanks. Your team logs it in SAP QM as usual: a notification against coil C-2367. Nothing new to learn.",
    nodes: ["sap"], links: [] },
  { title: "The SAP connector picks it up", text: "Within minutes the read-only connector pulls the new notification, the coil's production order, its heat and its delivery. No one exports anything.",
    nodes: ["sap", "odata", "staging"], links: [["sap", "odata"], ["odata", "staging"]] },
  { title: "Machine history joins in", text: "From Ignition, the annealing furnace's zone temperatures and alarms for the hours that coil was on the line. Lab results join from LIMS.",
    nodes: ["ignition", "mqtt", "mes", "drop", "staging"], links: [["ignition", "mqtt"], ["mqtt", "staging"], ["mes", "drop"], ["drop", "staging"]] },
  { title: "One plant model", text: "SAP's coil, Ignition's furnace tag and the lab's test now mean the same coil, the same station and the same hour. The ontology says so once; Ontop answers questions over it without copying the data again.",
    nodes: ["staging", "onto"], links: [["staging", "onto"]] },
  { title: "The agent investigates", text: "It lists causes: wrong chemistry, hot-mill finishing, rolling, annealing. It tests each against records and rules out three. Strip temperature on the annealing line was 1,008 °C against a 1,040 °C minimum.",
    nodes: ["onto", "agent"], links: [["onto", "agent"]] },
  { title: "Every claim is checked", text: "Each query is read-only and allowed only on listed tables. Each sentence in the finding cites a record, and a separate checker re-reads it. A claim with no record is dropped.",
    nodes: ["agent", "guard", "onto"], links: [["agent", "guard"], ["guard", "onto"]] },
  { title: "The twin shows it", text: "The annealing line turns red in 3D with the cause, 13 affected coils, which are still in the yard and which have shipped. The assistant answers follow-up questions with sources.",
    nodes: ["agent", "twin", "guard", "chat"], links: [["agent", "twin"], ["guard", "chat"]] },
  { title: "A person decides", text: "The quality engineer reads the draft 8D, checks the sources and approves. Only then can it go to the customer, or back into SAP through your own process.",
    nodes: ["agent", "eng", "sap"], links: [["agent", "eng"], ["eng", "sap"]] },
];
