// The signed-in workspace and the plants it has built. A workspace plant is drawn from its template's look
// (car, tractor or backhoe) with the client's own stations, from the snapshot the server made when it was built.
import { addPlant, PLANTS, type Snapshot } from "./plants";

export type WsPlant = { id: string; name: string; template: "car" | "tractor" | "backhoe"; location: string; stations: number; created_by: string; created_at: string };

async function call<T>(url: string, init?: RequestInit): Promise<T> {
  const r = await fetch(url, { credentials: "same-origin", ...init, headers: typeof init?.body === "string" ? { "content-type": "application/json" } : undefined });
  const j = await r.json().catch(() => null);
  if (!r.ok) throw new Error(typeof j?.detail === "string" ? j.detail : Array.isArray(j?.detail) ? j.detail.map((d: { msg: string }) => d.msg).join("; ") : `Request failed (${r.status})`);
  return j as T;
}

export const ws = {
  me: () => call<{ email: string | null; workspace: string; plants: WsPlant[] }>("/api/workspace"),
  plants: () => call<{ workspace: string; plants: WsPlant[] }>("/api/plants"),
  templates: () => call<{ templates: { id: string; name: string; product: string; stations: number }[]; kinds: Record<string, string> }>("/api/plant-templates"),
  template: (t: string) => call<{ id: string; name: string; kinds: Record<string, string>; stations: TemplateStation[] }>(`/api/plant-templates/${t}`),
  create: (body: unknown) => call<{ id: string; name: string; stations: number; batches: number; readings: number; tags: number }>("/api/plants", { method: "POST", body: JSON.stringify(body) }),
  remove: (id: string) => call<{ ok: boolean }>(`/api/plants/${id}`, { method: "DELETE" }),
  reset: () => call<{ removed: number; workspace: string }>("/api/workspace/reset", { method: "POST" }),
};

export type TemplateStation = { id: string; name: string; shop: string; kind: string; required: string | null; measure: { label: string; unit: string; lo: number | null; hi: number | null; mean: number } | null };

/** Fetch a workspace plant's snapshot and register it, so the twin can open it like a demo plant. */
export async function loadPlant(key: string) {
  if (key in PLANTS) return PLANTS[key];
  const r = await call<{ id: string; name: string; template: "car" | "tractor" | "backhoe"; snapshot: Snapshot }>(`/api/plants/${key}/snapshot`);
  return addPlant(key, r.name, r.template, r.snapshot);
}
