// Maya, the guide. She watches where the user is and what they clicked, and says what it means for them
// and what to look at next. Everything she says is worked out from the twin's own data; free-text questions
// go to the investigation service when it is reachable.
import { PLANTS, PLANT_LIST, rpn, type Mode, type Moment, type PlantId } from "./plants";
import { NODES, STORY } from "./arch";
import { CLOUDS, type CloudId } from "./cloud";
import { findItem, pick, zoneStory } from "./cloudzones";
import type { ArchCtx, View } from "./store";

export type Action =
  | { kind: "plant"; plant: PlantId }
  | { kind: "arch"; section?: "flow" | "cloud" | "infra" }
  | { kind: "home" }
  | { kind: "mode"; mode: Mode }
  | { kind: "moment"; moment: Moment }
  | { kind: "station"; id: string }
  | { kind: "play" }
  | { kind: "ask"; q: string };
export interface Chip { label: string; action: Action }
export interface Tip { key: string; title: string; text: string; chips: Chip[] }

export interface Ctx {
  view: View; plant: PlantId; mode: Mode; moment: Moment; selected: string | null; agentStep: number; arch: ArchCtx;
}

const BENEFIT = "Ask me what this is worth";

export function advise(c: Ctx): Tip {
  if (c.view === "home") return {
    key: "home", title: "Hi, I'm Maya",
    text: "I'll guide you through each twin and tell you what each part means for your plant. If you run IT, start with how the data flows. If you run quality or operations, open the stainless steel or car plant and watch one night's fault reach a customer.",
    chips: [
      { label: "How the data flows", action: { kind: "arch" } },
      { label: "Open stainless steel", action: { kind: "plant", plant: "steel" } },
      { label: "Open car assembly", action: { kind: "plant", plant: "car" } },
      { label: "What would this save us?", action: { kind: "ask", q: "What would this save us?" } },
    ],
  };
  if (c.view === "arch") return adviseArch(c.arch);
  return advisePlant(c);
}

function adviseArch(a: ArchCtx): Tip {
  const cloud = a.cloud as CloudId;
  if (a.section === "infra") {
    const cl = CLOUDS.find((x) => x.id === cloud)!;
    return {
      key: `infra-${cloud}`, title: `What it takes to run on ${cl.label}`,
      text: `Each row is one need: compute, models, vector search, memory, the plant database, metadata, network and security, with the ${cl.label} service highlighted. A one-plant pilot needs about 14 vCPU and 44 GiB of RAM in the cloud plus one small VM at the plant. Use Download CSV to hand it to your cloud team.`,
      chips: [{ label: "See the cloud diagram", action: { kind: "arch", section: "cloud" } }, { label: "Is our data safe?", action: { kind: "ask", q: "Is our data safe?" } }],
    };
  }
  if (a.section === "cloud") {
    const cl = CLOUDS.find((x) => x.id === cloud)!;
    const f = a.picked ? findItem(a.picked) : null;
    if (f) return {
      key: `cloud-${cloud}-${f.item.id}`, title: pick(f.item.name, cloud),
      text: `${f.item.what} It sits in ${f.zone.title.toLowerCase()}.${cloudBenefit(f.item.id) ? " For you this means: " + cloudBenefit(f.item.id) : ""}`,
      chips: [{ label: "Play the cloud tour", action: { kind: "play" } }, { label: "Is our data safe?", action: { kind: "ask", q: "Is our data safe?" } }],
    };
    if (a.step >= 0) { const st = zoneStory(cloud)[a.step]; return { key: `cloud-step-${cloud}-${a.step}`, title: st.title, text: st.text, chips: [] }; }
    return {
      key: `cloud-${cloud}`, title: `Deploying on ${cl.label}`,
      text: `Everything runs inside your own ${cl.label} account, so your security team reviews it like any other workload. Switch between Azure, AWS and Google Cloud to compare the services. Your IT team usually picks the cloud you already have a contract with.`,
      chips: [{ label: "Play the cloud tour", action: { kind: "play" } }, { label: "Infra requirements", action: { kind: "arch", section: "infra" } }, { label: "Back to the data flow", action: { kind: "arch", section: "flow" } }],
    };
  }
  const n = a.picked ? NODES.find((x) => x.id === a.picked) : null;
  if (n) return {
    key: `flow-${n.id}`, title: n.title,
    text: `${n.what} ${n.safe} Why it matters to you: ${flowBenefit(n.id)}`,
    chips: [{ label: "Play the tour", action: { kind: "play" } }, { label: "See it on Azure, AWS or GCP", action: { kind: "arch", section: "cloud" } }],
  };
  if (a.step >= 0) { const st = STORY[a.step]; return { key: `flow-step-${a.step}`, title: st.title, text: st.text, chips: [] }; }
  return {
    key: "flow", title: "How your data reaches the AI",
    text: "Left to right: your systems stay as they are, read-only connectors bring the data in, one plant model joins it, the AI investigates and a person approves. Press Play the tour and I'll walk you through one complaint. Click any block and I'll tell you what it means for you.",
    chips: [{ label: "Play the tour", action: { kind: "play" } }, { label: "Cloud deployment", action: { kind: "arch", section: "cloud" } }, { label: "Do we need to change SAP?", action: { kind: "ask", q: "Do we need to change SAP?" } }],
  };
}

function flowBenefit(id: string): string {
  return ({
    sap: "no SAP change and no new licences; your SAP team only grants a read-only role.",
    ignition: "you reuse the machine data you already collect, so no new sensors to start.",
    mes: "lab and line records you already keep become evidence, not just archives.",
    files: "you can start in week one with spreadsheets, before any integration is approved.",
    odata: "a vendor-supported, read-only path your SAP basis team already knows.",
    mqtt: "machine values arrive as they change, so issues are caught in minutes, not at the customer.",
    drop: "nothing is lost because it lives outside SAP.",
    staging: "one place where a coil's whole history can be read, from heat to customer.",
    onto: "the same questions work in every plant, so the second plant costs far less than the first.",
    agent: "investigations that take engineers days start with a ranked, evidenced cause in minutes.",
    guard: "every statement can be traced to a record, which is what an auditor or customer will ask for.",
    twin: "managers see where the problem is without reading tables.",
    eng: "your engineers stay in control; the AI drafts, they decide.",
    chat: "anyone can ask about a lot or machine in plain words and get the record behind the answer.",
  } as Record<string, string>)[id] ?? "it keeps the investigation fast and checkable.";
}

function cloudBenefit(id: string): string {
  return ({
    sap: "no change to SAP beyond a read-only user.", ign: "no new hardware on the line.",
    gw: "no inbound firewall rules at the plant, which security teams approve quickly.",
    net: "plant data never crosses the public internet.", pipe: "SAP data arrives without anyone exporting files.",
    mqtt: "machine alarms reach the AI within seconds.", edge: "one protected front door instead of many exposed services.",
    apps: "containers scale down at night, so you pay mostly for daytime use.", idp: "no new passwords; leavers lose access automatically.",
    db: "standard Postgres, so your data is never locked in.", files: "reports and raw exports are kept for audits.",
    onto: "one plant model reused across sites.", llm: "the model runs in your account; your data is not used to train it.",
    kv: "no secrets in code or emails.", pl: "databases and the model are invisible from the internet.",
    mon: "you can see the cost and duration of every investigation.", reg: "only signed, scanned releases run.",
    ci: "repeatable deployments to a second plant or region.",
    link: "plant data never crosses the public internet.", pe: "databases and the model are invisible from the internet.",
    fd: "one protected front door instead of many exposed services.", apim: "every call is checked against the user's role.",
    pg: "standard Postgres, so your data is never locked in.", lake: "raw records are kept for audits and reprocessing.",
    stream: "machine alarms reach the AI within seconds.", vec: "the agent finds the right tables and past 8Ds quickly.",
    ast: "no query can change data.", sandbox: "a runaway query can't slow your systems.", ledger: "every statement in the 8D can be traced to a record.",
    hitl: "your engineers stay in control.", mask: "personal data never reaches the model.", region: "data stays in the country you choose.",
    gh: "repeatable, auditable releases.", plc: "no change on the line.", scada: "you reuse the data you already collect.",
  } as Record<string, string>)[id] ?? "";
}

function advisePlant(c: Ctx): Tip {
  const p = PLANTS[c.plant], d = p.data, unit = p.unit;
  const capa = d.capa.station, faultName = p.station[capa]?.name ?? "the line";
  if (c.selected && p.station[c.selected]) {
    const s = p.station[c.selected], m = c.moment;
    const isFault = s.id === capa && m > 0;
    return {
      key: `st-${c.plant}-${s.id}-${m}-${c.mode}`, title: s.name,
      text: isFault
        ? `This is where it went wrong. ${s.alert[m]?.text ?? ""} The rule "${s.rule}" was broken and nobody was told. A rule check on the ${s.system} data would have raised it the same night, before any ${unit} shipped.`
        : `Data here comes from ${s.system}. The rule that matters is "${s.rule}". Its risk score is ${rpn(s, m)}${s.fmea.d >= 6 ? ", mainly because the problem is hard to detect here" : ""}. ${s.ruleState[m].level === "ok" ? "Nothing is outside the rule right now." : s.ruleState[m].text + "."}`,
      chips: isFault
        ? [{ label: "Watch the AI find it", action: { kind: "mode", mode: "agent" } }, { label: `Which ${unit}s broke the limit?`, action: { kind: "ask", q: "Show readings outside limits" } }, { label: BENEFIT, action: { kind: "ask", q: "What would this save us?" } }]
        : [{ label: `Show ${faultName}`, action: { kind: "station", id: capa } }, { label: "Which station has the lowest OEE?", action: { kind: "ask", q: "Which station has the lowest OEE?" } }],
    };
  }
  const m = c.moment;
  const byMode: Partial<Record<Mode, Tip>> = {
    live: m === 0 ? {
      key: `live0-${c.plant}`, title: d.name,
      text: `This is a normal shift: ${p.blurb.flow.toLowerCase()}. Every station writes records as it works. Next, jump to the night the fault starts; it's the part your team never sees today.`,
      chips: [{ label: "Show the hidden fault", action: { kind: "moment", moment: 1 } }, { label: `Open ${faultName}`, action: { kind: "station", id: capa } }],
    } : m === 1 ? {
      key: `live1-${c.plant}`, title: "The fault nobody sees",
      text: `${d.live[1].text} Today you'd find out from the customer. With the twin, this station turns red the same night.`,
      chips: [{ label: `Open ${faultName}`, action: { kind: "station", id: capa } }, { label: "Jump to the complaint", action: { kind: "moment", moment: 2 } }],
    } : {
      key: `live2-${c.plant}`, title: "The customer finds it",
      text: `${d.live[2].text} This is where engineers usually spend days pulling records. Let me show you the AI doing it.`,
      chips: [{ label: "Run the AI investigation", action: { kind: "mode", mode: "agent" } }, { label: `Ask about ${d.claims[0]?.lot}`, action: { kind: "ask", q: `What happened to ${d.claims[0]?.lot}?` } }, { label: BENEFIT, action: { kind: "ask", q: "What would this save us?" } }],
    },
    yield: {
      key: `yield-${c.plant}-${m}`, title: "Yield and scrap",
      text: `${(d.yieldView[m].notes.map((n) => n.text).join(" ")) || "Yield looks healthy everywhere."} The lesson: yield dashboards alone would not have caught this.`,
      chips: [{ label: "Show the risk view", action: { kind: "mode", mode: "fmea" } }],
    },
    fmea: {
      key: `fmea-${c.plant}-${m}`, title: "FMEA risk",
      text: `${d.fmeaView[m].notes.map((n) => n.text).join(" ")} Your FMEA stops being a yearly document and moves with real data.`,
      chips: [{ label: "Deviations and CAPA", action: { kind: "mode", mode: "capa" } }],
    },
    capa: {
      key: `capa-${c.plant}-${m}`, title: "Deviations and CAPA",
      text: m === 2 ? `${d.capa.title}. Containment: ${d.capa.steps[0].text} Corrective action proposed: ${d.capa.steps[2].text}` : `${d.capaView[m].notes.map((n) => n.text).join(" ") || "No broken rules yet."} The twin raises the deviation even when nobody files one.`,
      chips: [{ label: "Run the AI investigation", action: { kind: "mode", mode: "agent" } }],
    },
    warranty: {
      key: `war-${c.plant}`, title: p.traceLabel,
      text: `Pick a claim and follow its ${unit} back through every station. The red stop is where the cause sits; the amber one is where it could have been caught. One trace replaces a day of spreadsheet work.`,
      chips: [{ label: "Run the AI investigation", action: { kind: "mode", mode: "agent" } }],
    },
    agent: {
      key: `agent-${c.plant}-${c.agentStep}`, title: "AI investigation",
      text: c.agentStep < 0 ? "Press play: the agent rules causes out one by one, citing a record for each, then contains the affected lots. The score shows how close it got to the true cause, which the simulator knows."
        : c.agentStep >= d.agent.steps.length ? `Done. It found the cause and contained the ${unit}s at risk. Every claim cites a record your engineer can open. ${BENEFIT.toLowerCase()}?`
        : `${d.agent.steps[c.agentStep].chip}: ${d.agent.steps[c.agentStep].text}`,
      chips: [{ label: "How does it connect to SAP?", action: { kind: "arch" } }, { label: BENEFIT, action: { kind: "ask", q: "What would this save us?" } }],
    },
    feed: {
      key: `feed-${c.plant}`, title: "Live feed",
      text: "These issues come from Ignition readings and SAP records as they arrive. Click a red station to open the issue, then let the agent investigate it.",
      chips: [{ label: "How do we connect this to our real systems?", action: { kind: "ask", q: "How do we connect this to our real systems?" } }],
    },
  };
  return byMode[c.mode] ?? byMode.live!;
}

/** Plain answers Maya can give without the investigation service. */
export function localAnswer(q: string, c: Ctx): string | null {
  const t = q.toLowerCase();
  const p = PLANTS[c.plant];
  if (/save|worth|roi|cost|benefit|money|value/.test(t)) {
    const plants = c.view === "plant" ? [p] : PLANT_LIST;
    const lines = plants.map((x) => `${x.label}: ${x.data.yieldView[2].notes.find((n) => n.tone === "bad")?.text ?? ""}`);
    return `In each twin one night's fault turns into a customer complaint. ${lines.join(" ")} Catching it the same night avoids that cost entirely, and the AI cuts the investigation from days to hours. These are simulated, assumed costs; with your data I can show the real ones.`;
  }
  if (/safe|secure|security|privacy|train/.test(t)) return "Yes. Connectors are read-only, nothing is written to SAP or the PLCs, everything runs in your own cloud account on a private network, and the language model does not train on your records. Every answer cites the record it came from.";
  if (/setup|long|weeks|timeline|start/.test(t)) return "The target is about four weeks per plant once read-only access is granted: week one with spreadsheets and the discovery scan, then SAP and Ignition connectors, then the plant model and a first investigation on your own history. It's a target, not a guarantee.";
  if (/change sap|sap change|modify sap|need.*sap/.test(t)) return "No. Your SAP team creates a read-only user for released OData services or CDS views. No custom code, no new tables, no writes. A discovery scan finds which tables and custom fields you actually use.";
  if (/\b(infra|infrastructure|sizing|vcpu|ram|cosmos|container apps|vector|ai search|bedrock|cohere|openmetadata|metadata)\b/.test(t)) return "Open Architecture → Infra requirements. It lists every service per cloud with sizing: for example Container Apps, Azure AI Search with Cohere embeddings and rerank, Cosmos DB for agent memory, PostgreSQL for the plant model and OpenMetadata for the catalog. A one-plant pilot is about 14 vCPU and 44 GiB of RAM in the cloud, plus one edge VM.";
  if (/which cloud|azure|aws|gcp|google cloud/.test(t)) return "Any of the three. The design is the same: a site connector, private link, containers, Postgres, a model in your account, and a key vault. Open Cloud deployment in the architecture to compare service by service, and Infra requirements for the sizing table.";
  return null;
}
