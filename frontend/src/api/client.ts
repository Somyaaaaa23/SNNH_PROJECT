/**
 * Typed client for Panchnama FastAPI endpoints.
 */

export type DecisionLabel =
  | "SHIP"
  | "SHIP_WITH_CANARY"
  | "HOLD"
  | "NEED_MORE_EVIDENCE";

export interface EvidenceProvenance {
  source: string;
  fetched_at: string;
  run_id?: string | null;
  version?: string | null;
  fetch_method?: string | null;
  synthetic: boolean;
  degraded: boolean;
}

export interface EvidenceItem {
  id: string;
  signal: string;
  value: Record<string, unknown>;
  direction: "safe" | "risky" | "neutral";
  reliability: number;
  contribution: number;
  provenance: EvidenceProvenance;
}

export interface ConflictItem {
  items: string[];
  description: string;
  effect_on_uncertainty: string | number;
}

export interface MissingEvidenceItem {
  signal: string;
  voi_rank: number;
  expected_uncertainty_reduction: number;
}

export interface PolicyResult {
  id: string;
  result: "pass" | "fail";
  type?: "hard" | "soft" | null;
}

export interface DecisionRecord {
  label: DecisionLabel;
  p_fail: number;
  interval: [number, number];
  reasoning_path: string[];
}

export interface OutcomeRecord {
  status: "GOOD" | "BAD";
  kind: string;
  recorded_at: string;
  details?: string | null;
  synthetic: boolean;
}

export interface SuspectItem {
  cause: string;
  target?: string | null;
  score: number;
  reason: string;
}

export interface AttributionRecord {
  primary_cause: string;
  suspects: SuspectItem[];
  recorded_at: string;
}

export interface AuditTraceRecord {
  trace_id: string;
  release_id: string;
  timestamp: string;
  evidence: EvidenceItem[];
  conflicts: ConflictItem[];
  missing_evidence: MissingEvidenceItem[];
  policies: PolicyResult[];
  decision: DecisionRecord;
  counterfactual: string | null;
  outcome: OutcomeRecord | null;
  attribution: AttributionRecord | null;
  prev_hash: string;
  record_hash: string;
}

export interface TraceBundle {
  trace: AuditTraceRecord;
  amendments: Record<string, unknown>[];
  latest_outcome: OutcomeRecord | null;
  latest_attribution: AttributionRecord | null;
  synthetic_metadata?: {
    synthetic: boolean;
    seed: number;
    release_index: number;
    degraded_source: string | null;
    expected_risk_profile: string;
  };
}

export interface ChainVerification {
  valid: boolean;
  checked_count: number;
  head_hash: string;
  first_broken_seq: number | null;
  first_broken_trace_id: string | null;
  first_broken_record_id: string | null;
  reason: string | null;
}

export interface SourceState {
  signal: string;
  alpha: number;
  beta: number;
  reliability: number;
  total_outcomes: number;
  recent_agreements: number[];
  rolling_agreement: number | null;
  drift_alert: boolean;
  blame_count: number;
}

export interface EvalSummary {
  total_traces: number;
  resolved_count: number;
  ece: number | null;
  brier: number | null;
  panchnama_bad_catch_rate: number | null;
  panchnama_false_hold_rate: number | null;
  baseline_bad_catch_rate: number | null;
  baseline_false_hold_rate: number | null;
  abstention_count: number;
}

export interface GraphPayload {
  nodes: Array<Record<string, unknown> & { id: string; kind: string; label: string }>;
  edges: Array<Record<string, unknown> & { source: string; target: string; relation: string }>;
}

export interface SyntheticGenerateParams {
  seed: number;
  release_index: number;
  degrade_source: string | null;
  degrade_after: number;
}

export interface ReplayRunParams {
  seed: number;
  count: number;
  degrade_source: string | null;
  degrade_after: number;
  reset_before: boolean;
}

async function parseJson<T>(res: Response): Promise<T> {
  if (!res.ok) {
    const text = await res.text();
    throw new Error(`API error ${res.status}: ${text || res.statusText}`);
  }
  return (await res.json()) as T;
}

export async function listTraces(limit = 50): Promise<TraceBundle[]> {
  const res = await fetch(`/api/traces?limit=${encodeURIComponent(limit)}`);
  const data = await parseJson<{ items: TraceBundle[]; count: number }>(res);
  return data.items;
}

export async function fetchTraceGraph(traceId: string): Promise<GraphPayload> {
  const res = await fetch(`/api/traces/${encodeURIComponent(traceId)}/graph`);
  return parseJson<GraphPayload>(res);
}

export async function generateSyntheticDecision(
  params: SyntheticGenerateParams
): Promise<TraceBundle> {
  const res = await fetch("/api/decisions/synthetic", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(params),
  });
  return parseJson<TraceBundle>(res);
}

export async function runSyntheticReplay(params: ReplayRunParams): Promise<{
  items: TraceBundle[];
  count: number;
  sources: SourceState[];
  eval_summary: EvalSummary;
  verification: ChainVerification;
}> {
  const res = await fetch("/api/replay/run", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(params),
  });
  return parseJson(res);
}

export async function recordTraceOutcome(
  traceId: string,
  payload: { status: "GOOD" | "BAD"; kind: "clean" | "rollback" | "hotfix" | "incident"; details?: string }
): Promise<{ bundle: TraceBundle; eval_summary: EvalSummary; sources: SourceState[] }> {
  const res = await fetch(`/api/traces/${encodeURIComponent(traceId)}/outcome`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return parseJson(res);
}

export async function triggerTamperDemo(traceId: string): Promise<{
  tampered_trace_id: string;
  verification: ChainVerification;
  items: TraceBundle[];
}> {
  const res = await fetch(`/api/traces/${encodeURIComponent(traceId)}/tamper-demo`, {
    method: "POST",
  });
  return parseJson(res);
}

export async function resetSystemState(): Promise<{
  reset: boolean;
  verification: ChainVerification;
  sources: SourceState[];
}> {
  const res = await fetch("/api/system/reset", { method: "POST" });
  return parseJson(res);
}

export async function verifyTraceChain(): Promise<ChainVerification> {
  const res = await fetch("/api/traces/verify");
  return parseJson<ChainVerification>(res);
}

export async function fetchSources(): Promise<SourceState[]> {
  const res = await fetch("/api/sources");
  const data = await parseJson<{ sources: SourceState[] }>(res);
  return data.sources;
}

export async function fetchEvalSummary(): Promise<EvalSummary> {
  const res = await fetch("/api/eval/summary");
  return parseJson<EvalSummary>(res);
}
