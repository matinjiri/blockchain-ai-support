export class ApiError extends Error {
  constructor(readonly status: number, message: string) { super(message); }
}

export async function api<T>(url: string, method = "GET", data?: object): Promise<T> {
  const response = await fetch(url, {
    method, cache: "no-store",
    headers: data ? { "Content-Type": "application/json" } : undefined,
    body: data ? JSON.stringify(data) : undefined,
  });
  if (!response.ok) {
    const body = await response.json().catch(() => undefined);
    throw new ApiError(response.status, typeof body?.detail === "string" ? body.detail : "Request could not be completed.");
  }
  return response.json();
}

export type Citation = { section_title: string; section_id: string; source_url: string; permalink?: string; scope?: string; corpus?: string };
export type Evidence = {
  route: string; route_reason: string; scope: string | null;
  grounding?: string;
  citations: Citation[]; retrieval: { status: string; reason: string; evidence_class?: string } | null;
  state_boundary: { local_chain_observation: string; exchange_internal_state: string };
  m2: { action: string; calls: { tool: string; arguments: Record<string, unknown> }[];
    results?: { evidence_source?: string; execution_status?: string }[] } | null;
};
export type Turn = {
  id: string; question: string; locale: "en" | "fa"; status: string; answer: string | null;
  result: Evidence | null; error_code: string | null; trace_id: string | null; latency_ms: number | null;
  created_at: string;
};
export type Conversation = {
  id: string; title: string; language: string; updated_at: string; created_at: string;
  status?: string; preview?: string;
};
export type Detail = Conversation & { turns: Turn[] };
export const title = (value: string) => value.replaceAll("_", " ");
export function timeLabel(ms: number | null | undefined) {
  if (ms == null) return "—";
  return ms >= 1000 ? `${(ms / 1000).toFixed(2)} s` : `${Math.round(ms)} ms`;
}
