"""Evaluation metrics and static baseline gate comparison (PRD Section 13 & 14)."""

from __future__ import annotations

from typing import Any, Sequence


def static_baseline_gate(evidence: Sequence[dict[str, Any]]) -> str:
    """Simple static CI rule baseline: SHIP iff tests pass and coverage delta >= 0."""
    by_sig = {item["signal"]: item["value"] for item in evidence}
    tests = by_sig.get("test_results")
    cov = by_sig.get("coverage")
    if tests is None or cov is None:
        return "HOLD"
    newly_failing = int(tests.get("newly_failing", 1))
    pass_rate = float(tests.get("pass_rate", 0.0))
    line_delta = float(cov.get("line_delta", -1.0))
    if newly_failing == 0 and pass_rate >= 0.95 and line_delta >= 0.0:
        return "SHIP"
    return "HOLD"


def compute_brier(probs: Sequence[float], labels: Sequence[int]) -> float:
    """Compute Brier score (mean squared error of failure probabilities)."""
    if not probs:
        return 0.0
    return round(sum((p - y) ** 2 for p, y in zip(probs, labels)) / len(probs), 4)


def compute_ece(probs: Sequence[float], labels: Sequence[int], n_bins: int = 5) -> float:
    """Compute Expected Calibration Error across equal-width probability bins."""
    if not probs:
        return 0.0
    n = len(probs)
    ece = 0.0
    for b in range(n_bins):
        low = b / n_bins
        high = (b + 1) / n_bins
        indices = [
            i
            for i, p in enumerate(probs)
            if (low <= p < high) or (b == n_bins - 1 and p == 1.0)
        ]
        if not indices:
            continue
        avg_p = sum(probs[i] for i in indices) / len(indices)
        avg_y = sum(labels[i] for i in indices) / len(indices)
        ece += (len(indices) / n) * abs(avg_p - avg_y)
    return round(ece, 4)


def evaluate_replay_bundles(bundles: Sequence[dict[str, Any]]) -> dict[str, Any]:
    """Compute honest observed metrics across resolved trace bundles."""
    resolved = [b for b in bundles if b.get("latest_outcome") is not None]
    if not resolved:
        return {
            "total_traces": len(bundles),
            "resolved_count": 0,
            "ece": None,
            "brier": None,
            "panchnama_bad_catch_rate": None,
            "panchnama_false_hold_rate": None,
            "baseline_bad_catch_rate": None,
            "baseline_false_hold_rate": None,
            "abstention_count": sum(
                1
                for b in bundles
                if b["trace"]["decision"]["label"] == "NEED_MORE_EVIDENCE"
            ),
        }

    probs: list[float] = []
    labels: list[int] = []
    p_bad_total = 0
    p_bad_caught = 0
    p_good_total = 0
    p_false_hold = 0
    b_bad_caught = 0
    b_false_hold = 0
    abstentions = 0

    for b in resolved:
        trace = b["trace"]
        outcome = b["latest_outcome"]
        y = 1 if outcome["status"] == "BAD" else 0
        p_fail = float(trace["decision"]["p_fail"])
        verdict = trace["decision"]["label"]
        base_verdict = static_baseline_gate(trace["evidence"])

        probs.append(p_fail)
        labels.append(y)

        if verdict == "NEED_MORE_EVIDENCE":
            abstentions += 1

        if y == 1:
            p_bad_total += 1
            if verdict in ("HOLD", "NEED_MORE_EVIDENCE", "SHIP_WITH_CANARY"):
                p_bad_caught += 1
            if base_verdict == "HOLD":
                b_bad_caught += 1
        else:
            p_good_total += 1
            if verdict == "HOLD":
                p_false_hold += 1
            if base_verdict == "HOLD":
                b_false_hold += 1

    return {
        "total_traces": len(bundles),
        "resolved_count": len(resolved),
        "ece": compute_ece(probs, labels),
        "brier": compute_brier(probs, labels),
        "panchnama_bad_catch_rate": round(p_bad_caught / p_bad_total, 4) if p_bad_total else None,
        "panchnama_false_hold_rate": round(p_false_hold / p_good_total, 4) if p_good_total else None,
        "baseline_bad_catch_rate": round(b_bad_caught / p_bad_total, 4) if p_bad_total else None,
        "baseline_false_hold_rate": round(b_false_hold / p_good_total, 4) if p_good_total else None,
        "abstention_count": abstentions,
    }
