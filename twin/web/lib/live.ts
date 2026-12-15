// Live data from the investigation service (same site, signed-in session). The static twin works
// without it; the "Live feed" view then says the service is not connected.

export interface LotState { batch_id: string; status: "shipped" | "in plant"; customer_id: string | null }
export interface Issue {
  id: string; station: string; station_name: string; type: string; source: string; title: string; detail: string;
  records: string[]; start: string | null; end: string | null; lots: LotState[];
  complaints: { complaint_id: string; batch_id: string; symptom: string }[];
}
export interface Hypothesis { id: string; claim: string; status: "open" | "confirmed" | "eliminated"; station: string | null; supports: string[]; against: string[] }
export interface Evidence { claim_id: string; claim: string; record_id: string; field: string; value: unknown; ok: boolean; why: string }
export interface Statement { text: string; cites: string[] }
export interface Investigation {
  run: string;
  case: { complaint_id: string; batch_id: string; customer_id: string; symptom: string; source_record: string };
  hypotheses: Hypothesis[]; trace: string[]; evidence: Evidence[];
  findings: { confirmed: Hypothesis | null; scope: LotState[]; rule: string | null; gaps: string[] };
  draft: Record<string, Statement[] | string[] | string | null>;
  approval: { by: string; decision: string; log: string } | null;
}
export interface ChatReply { answer: string; tool: string; station?: string | null; investigation?: Investigation | null }

async function call<T>(path: string, init?: RequestInit): Promise<T> {
  const r = await fetch(path, { credentials: "same-origin", headers: { "content-type": "application/json" }, ...init });
  if (r.redirected || !r.ok) throw new Error(`${path}: ${r.status}`);
  return r.json() as Promise<T>;
}

export const api = {
  alerts: () => call<{ through: string; issues: Issue[] }>("/api/alerts"),
  investigate: (complaintId: string) => call<Investigation>(`/api/investigate/${complaintId}`, { method: "POST" }),
  decide: (run: string, decision: "approved" | "rejected") =>
    call<Investigation>(`/api/decide/${run}`, { method: "POST", body: JSON.stringify({ decision }) }),
  chat: (message: string) => call<ChatReply>("/api/chat", { method: "POST", body: JSON.stringify({ message }) }),
};

// ---- the plant database: sources per station, connections, OEE, questions, ServiceNow ----
export interface Source { type: string; label: string; system: string; endpoint: string; auth?: string[]; items: { id: string; label: string; detail: string }[] }
export interface Conn { station: string; source_type: string; endpoint: string; items: string; created_by: string; created_at: string }
export interface Oee { shifts: { shift_start: string; availability: number; performance: number; quality: number; oee: number; downtime_min: number }[]; downtime: { reason: string; minutes: number }[]; source: string }
export interface Preview { source_table: string; cols: string[]; rows: Record<string, unknown>[] }

export const plantApi = {
  sources: (p: string, s: string) => call<{ sources: Source[]; connections: Conn[] }>(`/api/plant/${p}/station/${s}/sources`),
  connect: (p: string, s: string, type: string, items: string[]) =>
    call<{ ok: boolean; latency_ms: number; source: string; endpoint: string; preview: Preview; connections: Conn[] }>(`/api/plant/${p}/station/${s}/connect`, { method: "POST", body: JSON.stringify({ type, items }) }),
  connections: (p: string) => call<{ connections: Conn[] }>(`/api/plant/${p}/connections`),
  oee: (p: string, s: string) => call<Oee>(`/api/plant/${p}/station/${s}/oee`),
  ask: (p: string, q: string) => call<{ answer: string | null; sql: string[]; rows: number }>(`/api/plant/${p}/ask`, { method: "POST", body: JSON.stringify({ q }) }),
  raise: (body: { plant: string; short_description: string; description: string; lot: string; station: string }) =>
    call<{ number: string; mode: string; link: string | null }>("/api/servicenow/raise", { method: "POST", body: JSON.stringify({ ...body, kind: "problem" }) }),
};
