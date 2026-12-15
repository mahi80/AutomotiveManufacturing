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
