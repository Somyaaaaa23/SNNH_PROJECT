"""Tests for Policy Engine, Conflict Detector, VoI Gap Analyzer, Evidence Graph, and Counterfactuals."""

from __future__ import annotations

from backend.collectors.normalizer import normalize_signal
from backend.conflicts.detector import detect_conflicts
from backend.decision.core import EXPECTED_SIGNALS, build_trace_graph, evaluate_release
from backend.gaps.voi import analyze_gaps
from backend.policy.engine import evaluate_policies
from backend.trace.schema import EvidenceItem, EvidenceProvenance


def _ev(
    item_id: str,
    signal: str,
    value: dict,
    direction: str = "safe",
    reliability: float = 0.85,
    contribution: float = -0.35,
) -> EvidenceItem:
    return EvidenceItem(
        id=item_id,
        signal=signal,
        value=value,
        direction=direction,  # type: ignore[arg-type]
        reliability=reliability,
        contribution=contribution,
        provenance=EvidenceProvenance(
            source=f"synthetic:{signal}",
            fetched_at="2026-12-05T10:00:00Z",
            synthetic=True,
        ),
    )


def test_hard_policy_forces_hold_even_with_low_risk_signals() -> None:
    items = [
        _ev("ev_01", "test_results", {"pass_rate": 1.0, "newly_failing": 0}),
        _ev("ev_02", "coverage", {"line_delta": 0.03, "touched_module_coverage": 0.9}),
        _ev("ev_03", "static_analysis", {"new_warnings": 0, "critical_findings": 0}),
        _ev(
            "ev_04",
            "diff_risk",
            {"lines_changed": 30, "fragile_module_churn": 0.1, "has_migration": True},
        ),
        _ev("ev_05", "dependency_risk", {"changed_deps": 0, "known_vulns": 0}),
        _ev(
            "ev_06",
            "review_signals",
            {"approvals": 1, "review_minutes": 45, "unresolved_comments": 0},
        ),
    ]
    pol_eval = evaluate_policies(items)
    assert "migration_two_approvals" in pol_eval.hard_failures

    draft = evaluate_release(
        release_id="synthetic/repo#PR-mig@1234567",
        timestamp="2026-12-05T10:30:00Z",
        trace_id="tr_000010",
        evidence=items,
    )
    assert draft["decision"]["label"] == "HOLD"
    assert "migration_two_approvals" in (draft["counterfactual"] or "")


def test_conflict_detector_flags_opposing_signals_and_widens_interval() -> None:
    safe_tests = _ev(
        "ev_01",
        "test_results",
        {"pass_rate": 1.0, "newly_failing": 0},
        direction="safe",
        reliability=0.88,
        contribution=-0.65,
    )
    risky_diff = _ev(
        "ev_04",
        "diff_risk",
        {"lines_changed": 700, "fragile_module_churn": 0.9, "has_migration": False},
        direction="risky",
        reliability=0.84,
        contribution=0.72,
    )
    analysis = detect_conflicts([safe_tests, risky_diff])
    assert len(analysis.conflicts) == 1
    assert analysis.conflicts[0].items == ["ev_01", "ev_04"]
    assert analysis.uncertainty_penalty > 0.0


def test_voi_ranks_missing_signals_deterministically() -> None:
    items = [
        _ev("ev_02", "coverage", {"line_delta": 0.01, "touched_module_coverage": 0.8}),
        _ev("ev_03", "static_analysis", {"new_warnings": 0, "critical_findings": 0}),
    ]
    gaps = analyze_gaps(items, EXPECTED_SIGNALS, preliminary_p_fail=0.35)
    assert len(gaps.missing_evidence) == 4
    assert gaps.missing_evidence[0].voi_rank == 1
    assert gaps.missing_evidence[0].signal == "test_results"
    assert gaps.missing_evidence[0].expected_uncertainty_reduction >= gaps.missing_evidence[1].expected_uncertainty_reduction


def test_evidence_graph_exports_typed_nodes_and_conflict_edges() -> None:
    items = [
        normalize_signal(
            item_id="ev_01",
            signal="test_results",
            value={"pass_rate": 0.99, "newly_failing": 0},
            source="synthetic:test_results",
            fetched_at="2026-12-05T10:00:00Z",
            reliability=0.85,
            synthetic=True,
        ),
        normalize_signal(
            item_id="ev_02",
            signal="coverage",
            value={"line_delta": -0.05, "touched_module_coverage": 0.4},
            source="synthetic:coverage",
            fetched_at="2026-12-05T10:00:00Z",
            reliability=0.80,
            synthetic=True,
        ),
        normalize_signal(
            item_id="ev_03",
            signal="static_analysis",
            value={"new_warnings": 5, "critical_findings": 0},
            source="synthetic:static_analysis",
            fetched_at="2026-12-05T10:00:00Z",
            reliability=0.82,
            synthetic=True,
        ),
        normalize_signal(
            item_id="ev_04",
            signal="diff_risk",
            value={"lines_changed": 500, "fragile_module_churn": 0.8, "has_migration": False},
            source="synthetic:diff_risk",
            fetched_at="2026-12-05T10:00:00Z",
            reliability=0.80,
            synthetic=True,
        ),
    ]
    draft = evaluate_release(
        release_id="synthetic/repo#PR-graph@abcdef0",
        timestamp="2026-12-05T10:30:00Z",
        trace_id="tr_000011",
        evidence=items,
    )
    draft["prev_hash"] = "0" * 64
    draft["record_hash"] = "a" * 64
    graph = build_trace_graph(draft)
    node_kinds = {n["kind"] for n in graph["nodes"]}
    edge_relations = {e["relation"] for e in graph["edges"]}
    assert {"Release", "Signal", "Evidence", "Module"}.issubset(node_kinds)
    assert {"derived_from", "contradicts"}.issubset(edge_relations)
