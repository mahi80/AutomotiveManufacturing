import { useMemo } from "react";
import { create } from "zustand";
import { PLANTS, type LiveTags, type Mode, type Moment, type Snapshot } from "./plants";
import { api, type ChatReply, type Investigation, type Issue } from "./live";

export type Fx = "high" | "medium" | "low";
export type View = "home" | "plant" | "arch";

export interface ArchCtx { section: "flow" | "cloud" | "infra"; cloud: string; picked: string | null; step: number }
interface TwinState {
  liveAgent: Partial<Record<string, Snapshot["agent"]>>; // a live run replaces the scripted example for that plant
  setLiveAgent: (p: string, a: Snapshot["agent"] | null) => void;
  archCtx: ArchCtx;
  setArchCtx: (c: ArchCtx) => void;
  panelOpen: boolean;
  setPanelOpen: (open: boolean) => void;
  view: View;
  setView: (view: View) => void;
  openPlant: (plant: string) => void;
  plant: string; // a plant key: a demo plant's id or a workspace plant's id
  mode: Mode;
  moment: Moment;
  selected: string | null;
  claimId: string | null;
  agentStep: number; // -1 before the run starts
  agentPlaying: boolean;
  fx: Fx;
  drift: boolean; // slow camera orbit, for screen recordings
  setPlant: (plant: string) => void;
  setMode: (mode: Mode) => void;
  setMoment: (moment: Moment) => void;
  select: (id: string | null) => void;
  setClaim: (id: string | null) => void;
  playAgent: () => void;
  stepAgent: () => void;
  setFx: (fx: Fx) => void;
  setDrift: (drift: boolean) => void;
  // live feed from the investigation service
  feed: "idle" | "loading" | "ok" | "offline";
  feedThrough: string | null;
  issues: Issue[];
  liveTags: LiveTags;
  popup: string | null;                 // issue id shown in the "Issue detected" pop-up
  investigation: Investigation | null;
  investigating: boolean;
  chatOpen: boolean;
  chat: { who: "you" | "bot"; text: string }[];
  chatBusy: boolean;
  loadFeed: () => Promise<void>;
  openIssue: (id: string | null) => void;
  investigate: (complaintId: string) => Promise<void>;
  decide: (decision: "approved" | "rejected") => Promise<void>;
  setChatOpen: (open: boolean) => void;
  ask: (text: string) => Promise<void>;
}

export const useTwin = create<TwinState>((set, get) => ({
  archCtx: { section: "flow", cloud: "azure", picked: null, step: -1 },
  setArchCtx: (archCtx) => set({ archCtx }),
  panelOpen: typeof window === "undefined" || window.innerWidth >= 1500,
  setPanelOpen: (panelOpen) => set({ panelOpen }),
  view: "home",
  setView: (view) => set({ view, selected: null, popup: null }),
  openPlant: (plant) => { get().setPlant(plant); set({ view: "plant" }); },
  plant: "steel",
  mode: "live",
  moment: 0,
  selected: null,
  claimId: null,
  agentStep: -1,
  agentPlaying: false,
  liveAgent: {},
  setLiveAgent: (p, a) => set((s) => { const next = { ...s.liveAgent }; if (a) next[p] = a; else delete next[p]; return { liveAgent: next, agentStep: -1, agentPlaying: false }; }),
  fx: "high",
  drift: false,
  setPlant: (plant) => set({ plant, popup: null, mode: "live", moment: 0, selected: null, claimId: null, agentStep: -1, agentPlaying: false }),
  setMode: (mode) =>
    set((s) => ({
      mode,
      selected: null,
      // the claim and the investigation both happen after the customer rejection
      moment: mode === "warranty" || mode === "agent" ? 2 : s.moment,
      claimId: mode === "warranty" ? s.claimId ?? PLANTS[s.plant].data.claims[0].id : s.claimId,
      agentStep: mode === "agent" ? -1 : s.agentStep,
      agentPlaying: false,
    })),
  setMoment: (moment) => set({ moment, selected: null }),
  select: (selected) => set((s) => ({ selected, panelOpen: selected ? true : s.panelOpen })),
  setClaim: (claimId) => set({ claimId, selected: null }),
  playAgent: () => set({ agentStep: 0, agentPlaying: true, selected: null }),
  stepAgent: () => {
    const { agentStep, plant, liveAgent } = get();
    const last = (liveAgent[plant] ?? PLANTS[plant].data.agent).steps.length - 1;
    if (agentStep >= last) set({ agentPlaying: false, agentStep: last + 1 });
    else set({ agentStep: agentStep + 1 });
  },
  setFx: (fx) => set({ fx }),
  setDrift: (drift) => set({ drift }),
  feed: "idle",
  feedThrough: null,
  issues: [],
  liveTags: {},
  popup: null,
  investigation: null,
  investigating: false,
  chatOpen: false,
  chat: [],
  chatBusy: false,
  loadFeed: async () => {
    if (get().feed === "loading") return;
    set({ feed: "loading" });
    try {
      const { through, issues } = await api.alerts();
      const liveTags: LiveTags = {};
      for (const i of issues) liveTags[i.station] = { level: "bad", text: "Issue detected" };
      set({ feed: "ok", feedThrough: through, issues, liveTags });
    } catch {
      set({ feed: "offline", issues: [], liveTags: {} });
    }
  },
  openIssue: (popup) => set({ popup }),
  investigate: async (complaintId) => {
    set({ investigating: true, popup: null, selected: null, mode: "feed" });
    try {
      const investigation = await api.investigate(complaintId);
      const st = investigation.findings.confirmed?.station ?? null;
      set((s) => ({ investigation, investigating: false,
        liveTags: st ? { ...s.liveTags, [st]: { level: "bad", text: "Cause found here" } } : s.liveTags }));
    } catch {
      set({ investigating: false });
    }
  },
  decide: async (decision) => {
    const inv = get().investigation;
    if (!inv) return;
    try { set({ investigation: await api.decide(inv.run, decision) }); } catch { /* keep the draft on screen */ }
  },
  setChatOpen: (chatOpen) => set({ chatOpen }),
  ask: async (text) => {
    const q = text.trim();
    if (!q || get().chatBusy) return;
    set((s) => ({ chat: [...s.chat, { who: "you", text: q }], chatBusy: true, chatOpen: true }));
    let reply: ChatReply | null = null;
    try { reply = await api.chat(q); } catch { /* shown below */ }
    set((s) => ({ chatBusy: false, chat: [...s.chat, { who: "bot", text: reply?.answer ?? "The investigation service is not reachable from this page." }],
      ...(reply?.investigation ? { investigation: reply.investigation, mode: "feed" as Mode } : {}) }));
  },
}));

/** The kind of the open plant (car, tractor, ...), for code that draws by kind. */
export const useKind = () => useTwin((s) => PLANTS[s.plant]?.id ?? "steel");

export const usePlant = () => {
  const id = useTwin((s) => s.plant);
  const live = useTwin((s) => s.liveAgent[id]);
  return useMemo(() => (live ? { ...PLANTS[id], data: { ...PLANTS[id].data, agent: live } } : PLANTS[id]), [id, live]);
};

export const useClaim = () => {
  const plant = usePlant();
  const id = useTwin((s) => s.claimId);
  return plant.data.claims.find((c) => c.id === id) ?? null;
};
