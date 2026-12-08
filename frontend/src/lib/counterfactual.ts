/**
 * Client-side Tarazu live counterfactual recomputation using API contributions.
 * Mirrors backend/decision/core.py thresholds and sigmoid scoring.
 */

import type { AuditTraceRecord, DecisionLabel, EvidenceItem } from "../api/client";

const PRIOR_LOG_ODDS = -0.85;
const MIN_SIGNALS = 3;

export interface TarazuRecomputeResult {
  pFail: number;
  interval: [number, number];
  label: DecisionLabel;
  safeWeight: number;
  riskyWeight: number;
  marginLogOdds: number;
  activeCount: number;
}

function sigmoid(x: number): number {
  if (x >= 0) {
    const z = Math.exp(-x);
    return 1 / (1 + z);
  }
  const z = Math.exp(x);
  return z / (1 + z);
}

export function recomputeFromWeights(
  trace: AuditTraceRecord,
  multipliers: Record<string, number>
): TarazuRecomputeResult {
  const activeItems = trace.evidence.filter((item) => (multipliers[item.id] ?? 1) > 0);
  const softPenalty = trace.policies
    .filter((p) => p.result === "fail" && p.type === "soft")
    .length * 0.35;
  const hasHardFailure = trace.policies.some(
    (p) => p.result === "fail" && p.type === "hard"
  );

  let safeWeight = 0;
  let riskyWeight = 0;
  let contribSum = 0;

  for (const item of activeItems) {
    const mult = multipliers[item.id] ?? 1;
    const scaled = item.contribution * mult;
    contribSum += scaled;
    if (scaled < 0) {
      safeWeight += Math.abs(scaled);
    } else if (scaled > 0) {
      riskyWeight += scaled;
    }
  }

  const totalLogOdds = PRIOR_LOG_ODDS + contribSum + softPenalty;
  const pFail = Number(sigmoid(totalLogOdds).toFixed(4));
  const missingCount =
    trace.missing_evidence.length + (trace.evidence.length - activeItems.length);
  const meanRel =
    activeItems.length > 0
      ? activeItems.reduce((acc, it) => acc + it.reliability, 0) / activeItems.length
      : 0.5;
  const halfWidth = Math.min(
    0.38,
    Math.max(0.05, 0.05 + 0.14 * (1 - meanRel) + 0.04 * missingCount)
  );
  const low = Number(Math.max(0, pFail - halfWidth).toFixed(4));
  const high = Number(Math.min(1, pFail + halfWidth).toFixed(4));

  let label: DecisionLabel;
  if (hasHardFailure) {
    label = "HOLD";
  } else if (activeItems.length < MIN_SIGNALS || missingCount >= 3) {
    label = "NEED_MORE_EVIDENCE";
  } else if (pFail >= 0.5) {
    label = "HOLD";
  } else if (pFail >= 0.22 || high >= 0.4) {
    label = "SHIP_WITH_CANARY";
  } else {
    label = "SHIP";
  }

  return {
    pFail,
    interval: [low, high],
    label,
    safeWeight: Number(safeWeight.toFixed(4)),
    riskyWeight: Number(riskyWeight.toFixed(4)),
    marginLogOdds: Number(totalLogOdds.toFixed(4)),
    activeCount: activeItems.length,
  };
}

export function findSmallestFlipItem(trace: AuditTraceRecord): EvidenceItem | null {
  const base = recomputeFromWeights(trace, {});
  let best: { item: EvidenceItem; cost: number } | null = null;

  for (const item of trace.evidence) {
    const without = recomputeFromWeights(trace, { [item.id]: 0 });
    if (without.label !== base.label && without.label !== "NEED_MORE_EVIDENCE") {
      const cost = Math.abs(item.contribution);
      if (!best || cost < best.cost) {
        best = { item, cost };
      }
    }
  }
  return best ? best.item : null;
}
