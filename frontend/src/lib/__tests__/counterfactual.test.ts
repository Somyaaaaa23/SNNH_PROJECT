import { describe, expect, it } from "vitest";
import type { AuditTraceRecord } from "../../api/client";
import { findSmallestFlipItem, recomputeFromWeights } from "../counterfactual";

const sampleTrace: AuditTraceRecord = {
  trace_id: "tr_000001",
  release_id: "synthetic/demo#PR-101@abc1234",
  timestamp: "2026-12-05T10:00:00Z",
  evidence: [
    {
      id: "ev_01",
      signal: "test_results",
      value: { pass_rate: 0.99, newly_failing: 0 },
      direction: "safe",
      reliability: 0.84,
      contribution: -0.63,
      provenance: { source: "synthetic:test_results", fetched_at: "2026-12-05T09:55:00Z", synthetic: true, degraded: false },
    },
    {
      id: "ev_02",
      signal: "coverage",
      value: { line_delta: 0.02 },
      direction: "safe",
      reliability: 0.76,
      contribution: -0.32,
      provenance: { source: "synthetic:coverage", fetched_at: "2026-12-05T09:56:00Z", synthetic: true, degraded: false },
    },
    {
      id: "ev_03",
      signal: "static_analysis",
      value: { new_warnings: 0 },
      direction: "safe",
      reliability: 0.80,
      contribution: -0.28,
      provenance: { source: "synthetic:static_analysis", fetched_at: "2026-12-05T09:57:00Z", synthetic: true, degraded: false },
    },
    {
      id: "ev_04",
      signal: "diff_risk",
      value: { lines_changed: 750 },
      direction: "risky",
      reliability: 0.78,
      contribution: 1.55,
      provenance: { source: "synthetic:diff_risk", fetched_at: "2026-12-05T09:58:00Z", synthetic: true, degraded: false },
    },
  ],
  conflicts: [],
  missing_evidence: [],
  policies: [],
  decision: {
    label: "SHIP_WITH_CANARY",
    p_fail: 0.37,
    interval: [0.28, 0.46],
    reasoning_path: [],
  },
  counterfactual: null,
  outcome: null,
  attribution: null,
  prev_hash: "0".repeat(64),
  record_hash: "a".repeat(64),
};

describe("Tarazu counterfactual live recomputation", () => {
  it("tips verdict toward SHIP when high-risk contribution is zeroed out", () => {
    const base = recomputeFromWeights(sampleTrace, {});
    const withoutDiff = recomputeFromWeights(sampleTrace, { ev_04: 0 });
    expect(withoutDiff.pFail).toBeLessThan(base.pFail);
    expect(withoutDiff.label).toBe("SHIP");
  });

  it("identifies the genuinely smallest single-item flip (ev_01 |0.63| < ev_04 |1.55|)", () => {
    const flipper = findSmallestFlipItem(sampleTrace);
    expect(flipper?.id).toBe("ev_01");
    const flipped = recomputeFromWeights(sampleTrace, { [flipper!.id]: 0 });
    expect(flipped.label).toBe("HOLD");
  });
});
