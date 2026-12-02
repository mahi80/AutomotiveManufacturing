import { create } from "zustand";
import { PLANTS, type Mode, type Moment, type PlantId } from "./plants";

export type Fx = "high" | "medium" | "low";

interface TwinState {
  plant: PlantId;
  mode: Mode;
  moment: Moment;
  selected: string | null;
  claimId: string | null;
  agentStep: number; // -1 before the run starts
  agentPlaying: boolean;
  fx: Fx;
  drift: boolean; // slow camera orbit, for screen recordings
  setPlant: (plant: PlantId) => void;
  setMode: (mode: Mode) => void;
  setMoment: (moment: Moment) => void;
  select: (id: string | null) => void;
  setClaim: (id: string | null) => void;
  playAgent: () => void;
  stepAgent: () => void;
  setFx: (fx: Fx) => void;
  setDrift: (drift: boolean) => void;
}

export const useTwin = create<TwinState>((set, get) => ({
  plant: "fasteners",
  mode: "live",
  moment: 0,
  selected: null,
  claimId: null,
  agentStep: -1,
  agentPlaying: false,
  fx: "high",
  drift: false,
  setPlant: (plant) => set({ plant, mode: "live", moment: 0, selected: null, claimId: null, agentStep: -1, agentPlaying: false }),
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
  select: (selected) => set({ selected }),
  setClaim: (claimId) => set({ claimId, selected: null }),
  playAgent: () => set({ agentStep: 0, agentPlaying: true, selected: null }),
  stepAgent: () => {
    const { agentStep, plant } = get();
    const last = PLANTS[plant].data.agent.steps.length - 1;
    if (agentStep >= last) set({ agentPlaying: false, agentStep: last + 1 });
    else set({ agentStep: agentStep + 1 });
  },
  setFx: (fx) => set({ fx }),
  setDrift: (drift) => set({ drift }),
}));

export const usePlant = () => PLANTS[useTwin((s) => s.plant)];

export const useClaim = () => {
  const plant = usePlant();
  const id = useTwin((s) => s.claimId);
  return plant.data.claims.find((c) => c.id === id) ?? null;
};
