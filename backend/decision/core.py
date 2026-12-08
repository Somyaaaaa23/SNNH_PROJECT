"""Aligned Decision Core: integrates collectors, conflicts, policies, VoI, calibration, and counterfactuals."""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any, Callable, Mapping, Optional, Sequence

from backend.conflicts.detector import detect_conflicts
from backend.decision.counterfactual import find_smallest_counterfactual
from backend.gaps.voi import analyze_gaps
from backend.graph.evidence_graph import build_evidence_graph
from backend.policy.engine import DEFAULT_POLICY_PATH, evaluate_policies
from backend.trace.schema import (
    DecisionLabel,
    DecisionRecord,
    EvidenceDirection,
    EvidenceItem,
)

EXPECTED_SIGNALS: tuple[str, ...] = (
    "test_results",
    "coverage",
    "static_analysis",
    "diff_risk",
    "dependency_risk",
    "review_signals",
)

PRIOR_LOG_ODDS = -0.85
MIN_SIGNALS_FOR_DECISION = 3


def sigmoid(x: float) -> float:
    """Numerically stable logistic sigmoid."""
    if x >= 0:
        z = math.exp(-x)
        return 1.0 / (1.0 + z)
    z = math.exp(x)
    return z / (1.0 + z)


def _raw_log_odds_for_item(item: EvidenceItem) -> tuple[float, str]:
    """Map normalized signal observations to an unscaled log-odds risk contribution."""
    v = item.value
    sig = item.signal

    if sig == "test_results":
        newly_failing = int(v.get("newly_failing", 0))
        pass_rate = float(v.get("pass_rate", 1.0))
        flaky_rate = float(v.get("flaky_rate", 0.0))
        if newly_failing > 0 or pass_rate < 0.95:
            raw = min(2.2, 0.45 * max(1, newly_failing) + 3.0 * max(0.0, 0.98 - pass_rate))
            return raw, f"test_results raised risk (pass_rate={pass_rate:.2f}, failing={newly_failing})"
        raw = -0.75 + min(0.4, flaky_rate * 1.2)
        return raw, f"test_results lowered risk (pass_rate={pass_rate:.2f})"

    if sig == "coverage":
        line_delta = float(v.get("line_delta", 0.0))
        mod_cov = float(v.get("touched_module_coverage", 0.75))
        if line_delta < 0 or mod_cov < 0.65:
            raw = min(1.5, max(0.0, -line_delta * 8.0) + max(0.0, (0.70 - mod_cov) * 2.0))
            return raw, f"coverage raised risk (delta={line_delta:+.3f}, module={mod_cov:.2f})"
        raw = -0.35 - min(0.3, max(0.0, line_delta) * 4.0)
        return raw, f"coverage lowered risk (delta={line_delta:+.3f}, module={mod_cov:.2f})"

    if sig == "static_analysis":
        critical = int(v.get("critical_findings", 0))
        warnings = int(v.get("new_warnings", 0))
        if critical > 0 or warnings >= 3:
            raw = min(2.0, 1.1 * critical + 0.12 * warnings)
            return raw, f"static_analysis raised risk (critical={critical}, warnings={warnings})"
        if warnings == 0:
            return -0.35, "static_analysis clean (0 warnings)"
        return 0.1 * warnings, f"static_analysis minor warnings ({warnings})"

    if sig == "diff_risk":
        lines = int(v.get("lines_changed", 0))
        churn = float(v.get("fragile_module_churn", 0.0))
        has_migration = bool(v.get("has_migration", False))
        if lines > 220 or churn > 0.45 or has_migration:
            raw = (
                min(1.0, max(0.0, lines - 150) / 500.0)
                + churn * 0.9
                + (0.55 if has_migration else 0.0)
            )
            return raw, f"diff_risk raised risk (lines={lines}, churn={churn:.2f}, migration={has_migration})"
        return -0.30, f"diff_risk contained (lines={lines}, churn={churn:.2f})"

    if sig == "dependency_risk":
        vulns = int(v.get("known_vulns", 0))
        changed = int(v.get("changed_deps", 0))
        if vulns > 0:
            raw = min(2.4, 1.3 * vulns + 0.15 * changed)
            return raw, f"dependency_risk raised risk (known_vulns={vulns}, changed={changed})"
        if changed > 0:
            return 0.15 * min(changed, 4), f"dependency_risk noted {changed} changed deps"
        return -0.25, "dependency_risk clean (0 changed, 0 vulns)"

    if sig == "review_signals":
        approvals = int(v.get("approvals", 0))
        unresolved = int(v.get("unresolved_comments", 0))
        minutes = int(v.get("review_minutes", 30))
        if approvals < 1 or unresolved > 0 or minutes < 10:
            raw = (0.65 if approvals < 1 else 0.0) + 0.25 * unresolved + (0.35 if minutes < 10 else 0.0)
            return raw, f"review_signals raised risk (approvals={approvals}, unresolved={unresolved})"
        return -0.40, f"review_signals supportive (approvals={approvals}, minutes={minutes})"

    if item.direction == "safe":
        return -0.50, f"{sig} pointed safe"
    if item.direction == "risky":
        return 0.60, f"{sig} pointed risky"
    return 0.0, f"{sig} neutral"


def _direction_from_contribution(contribution: float) -> EvidenceDirection:
    if contribution > 0.05:
        return "risky"
    if contribution < -0.05:
        return "safe"
    return "neutral"


def classify_decision(
    p_fail: float,
    interval_high: float,
    has_hard_failure: bool,
    evidence_count: int,
    missing_count: int,
    max_voi: float,
    conflict_count: int,
) -> DecisionLabel:
    """Map calibrated probability, uncertainty, gaps, and policies to a verdict."""
    if has_hard_failure:
        return "HOLD"
    if evidence_count < MIN_SIGNALS_FOR_DECISION or missing_count >= 3:
        return "NEED_MORE_EVIDENCE"
    if missing_count >= 1 and max_voi >= 0.14 and 0.18 <= p_fail <= 0.58:
        return "NEED_MORE_EVIDENCE"
    if p_fail >= 0.50:
        return "HOLD"
    if p_fail >= 0.22 or interval_high >= 0.40 or (conflict_count > 0 and p_fail >= 0.15):
        return "SHIP_WITH_CANARY"
    return "SHIP"


def evaluate_release(
    release_id: str,
    timestamp: str,
    trace_id: str,
    evidence: Sequence[EvidenceItem],
    reliability_overrides: Optional[Mapping[str, float]] = None,
    calibrator_fn: Optional[Callable[[float], float]] = None,
    policy_path: Path = DEFAULT_POLICY_PATH,
) -> dict[str, Any]:
    """Evaluate evidence through the full Panchnama decision pipeline."""
    prob_fn = calibrator_fn if calibrator_fn is not None else sigmoid

    # 1. Apply learned per-source reliabilities and compute log-odds contributions
    scored_items: list[EvidenceItem] = []
    reasoning_path: list[str] = []
    total_log_odds = PRIOR_LOG_ODDS

    for item in evidence:
        rel = (
            float(reliability_overrides[item.signal])
            if reliability_overrides and item.signal in reliability_overrides
            else item.reliability
        )
        rel = max(0.05, min(0.99, rel))
        raw_lo, explanation = _raw_log_odds_for_item(item)
        contribution = round(raw_lo * rel, 4)
        total_log_odds += contribution
        scored_items.append(
            item.model_copy(
                update={
                    "reliability": round(rel, 4),
                    "contribution": contribution,
                    "direction": _direction_from_contribution(contribution),
                }
            )
        )
        reasoning_path.append(
            f"{explanation} -> rel={rel:.2f}, contrib={contribution:+.4f}"
        )

    # 2. Policy Engine (YAML hard & soft rules)
    policy_eval = evaluate_policies(scored_items, policy_path=policy_path)
    total_log_odds += policy_eval.soft_risk_penalty
    for pol_id in policy_eval.hard_failures:
        reasoning_path.append(f"HARD POLICY FAILED: {pol_id}")
    for pol_id in policy_eval.soft_failures:
        reasoning_path.append(f"Soft policy warning: {pol_id} (+{policy_eval.soft_risk_penalty:.2f} log-odds)")

    # 3. Conflict Detector
    conflict_analysis = detect_conflicts(scored_items)
    for c in conflict_analysis.conflicts:
        reasoning_path.append(f"Conflict: {c.description} ({c.effect_on_uncertainty})")

    # 4. Preliminary probability + Value-of-Information Gap Analyzer
    if len(scored_items) == 0:
        prelim_p = 0.50
    else:
        prelim_p = round(float(prob_fn(total_log_odds)), 4)

    gap_analysis = analyze_gaps(
        evidence=scored_items,
        expected_signals=EXPECTED_SIGNALS,
        preliminary_p_fail=prelim_p,
    )

    # 5. Safe failure when evidence is absent or below minimum
    if len(scored_items) < MIN_SIGNALS_FOR_DECISION and not policy_eval.hard_failures:
        reason = (
            "No evidence provided; failing safely to NEED_MORE_EVIDENCE"
            if len(scored_items) == 0
            else f"Only {len(scored_items)} signals present (minimum {MIN_SIGNALS_FOR_DECISION}); failing safely"
        )
        reasoning_path.append(reason)
        decision = DecisionRecord(
            label="NEED_MORE_EVIDENCE",
            p_fail=0.50,
            interval=(0.15, 0.85),
            reasoning_path=reasoning_path,
        )
        counterfactual = find_smallest_counterfactual(
            current_label="NEED_MORE_EVIDENCE",
            scored_items=scored_items,
            missing_evidence=gap_analysis.missing_evidence,
            hard_failures=policy_eval.hard_failures,
            prior_log_odds=PRIOR_LOG_ODDS,
            soft_penalty=policy_eval.soft_risk_penalty,
            half_width=0.35,
            conflict_count=len(conflict_analysis.conflicts),
            max_voi=gap_analysis.max_voi_reduction,
            prob_fn=prob_fn,
            classify_fn=classify_decision,
        )
        return {
            "trace_id": trace_id,
            "release_id": release_id,
            "timestamp": timestamp,
            "evidence": [item.model_dump(mode="json") for item in scored_items],
            "conflicts": [c.model_dump(mode="json") for c in conflict_analysis.conflicts],
            "missing_evidence": [m.model_dump(mode="json") for m in gap_analysis.missing_evidence],
            "policies": [p.model_dump(mode="json") for p in policy_eval.results],
            "decision": decision.model_dump(mode="json"),
            "counterfactual": counterfactual,
            "outcome": None,
            "attribution": None,
        }

    # 6. Final calibrated probability & uncertainty interval
    p_fail = round(max(0.0, min(1.0, float(prob_fn(total_log_odds)))), 4)
    mean_rel = sum(item.reliability for item in scored_items) / max(1, len(scored_items))
    base_uncertainty = 0.05 + 0.14 * (1.0 - mean_rel)
    half_width = min(
        0.38,
        max(
            0.05,
            base_uncertainty
            + conflict_analysis.uncertainty_penalty
            + gap_analysis.uncertainty_penalty,
        ),
    )
    low = round(max(0.0, p_fail - half_width), 4)
    high = round(min(1.0, p_fail + half_width), 4)

    label = classify_decision(
        p_fail=p_fail,
        interval_high=high,
        has_hard_failure=bool(policy_eval.hard_failures),
        evidence_count=len(scored_items),
        missing_count=len(gap_analysis.missing_evidence),
        max_voi=gap_analysis.max_voi_reduction,
        conflict_count=len(conflict_analysis.conflicts),
    )

    calib_tag = "calibrated" if calibrator_fn is not None else "uncalibrated sigmoid"
    reasoning_path.append(
        f"{calib_tag}(log_odds={total_log_odds:+.4f}) -> p_fail={p_fail:.4f} [{low:.4f}, {high:.4f}] => {label}"
    )

    decision = DecisionRecord(
        label=label,
        p_fail=p_fail,
        interval=(low, high),
        reasoning_path=reasoning_path,
    )

    counterfactual = find_smallest_counterfactual(
        current_label=label,
        scored_items=scored_items,
        missing_evidence=gap_analysis.missing_evidence,
        hard_failures=policy_eval.hard_failures,
        prior_log_odds=PRIOR_LOG_ODDS,
        soft_penalty=policy_eval.soft_risk_penalty,
        half_width=half_width,
        conflict_count=len(conflict_analysis.conflicts),
        max_voi=gap_analysis.max_voi_reduction,
        prob_fn=prob_fn,
        classify_fn=classify_decision,
    )

    return {
        "trace_id": trace_id,
        "release_id": release_id,
        "timestamp": timestamp,
        "evidence": [item.model_dump(mode="json") for item in scored_items],
        "conflicts": [c.model_dump(mode="json") for c in conflict_analysis.conflicts],
        "missing_evidence": [m.model_dump(mode="json") for m in gap_analysis.missing_evidence],
        "policies": [p.model_dump(mode="json") for p in policy_eval.results],
        "decision": decision.model_dump(mode="json"),
        "counterfactual": counterfactual,
        "outcome": None,
        "attribution": None,
    }


def build_trace_graph(trace_payload: Mapping[str, Any]) -> dict[str, Any]:
    """Convenience helper to build the NetworkX Evidence Graph from a stored trace dict."""
    from backend.trace.schema import AuditTraceRecord

    record = AuditTraceRecord.model_validate(trace_payload)
    return build_evidence_graph(
        release_id=record.release_id,
        evidence=record.evidence,
        conflicts=record.conflicts,
        policies=record.policies,
        outcome=record.outcome,
    )
