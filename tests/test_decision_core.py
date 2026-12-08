"""Tests for the Phase 1 Decision Core."""

from __future__ import annotations

from backend.decision.core import evaluate_release
from backend.outcomes.synthetic import generate_synthetic_release
from backend.trace.schema import EvidenceItem, EvidenceProvenance


def test_empty_evidence_fails_safely_to_need_more_evidence() -> None:
    draft = evaluate_release(
        release_id="synthetic/repo#PR-0@0000000",
        timestamp="2026-12-05T10:00:00Z",
        trace_id="tr_000001",
        evidence=[],
    )
    assert draft["decision"]["label"] == "NEED_MORE_EVIDENCE"
    assert len(draft["missing_evidence"]) >= 5


def test_insufficient_evidence_never_returns_ship() -> None:
    only_green_tests = [
        EvidenceItem(
            id="ev_01",
            signal="test_results",
            value={"pass_rate": 1.0, "newly_failing": 0},
            direction="safe",
            reliability=0.95,
            contribution=0.0,
            provenance=EvidenceProvenance(
                source="synthetic:test_results",
                fetched_at="2026-12-05T10:00:00Z",
                synthetic=True,
            ),
        )
    ]
    draft = evaluate_release(
        release_id="synthetic/repo#PR-1@1111111",
        timestamp="2026-12-05T10:00:00Z",
        trace_id="tr_000002",
        evidence=only_green_tests,
    )
    assert draft["decision"]["label"] == "NEED_MORE_EVIDENCE"
    assert draft["decision"]["label"] != "SHIP"


def test_decision_core_produces_contributions_and_is_deterministic() -> None:
    cand = generate_synthetic_release(seed=1234, release_index=2)
    draft_a = evaluate_release(
        release_id=cand.release_id,
        timestamp=cand.timestamp,
        trace_id="tr_000003",
        evidence=cand.evidence,
    )
    draft_b = evaluate_release(
        release_id=cand.release_id,
        timestamp=cand.timestamp,
        trace_id="tr_000003",
        evidence=cand.evidence,
    )
    assert draft_a == draft_b
    assert len(draft_a["evidence"]) == len(cand.evidence)
    assert any(item["contribution"] != 0.0 for item in draft_a["evidence"])
    low, high = draft_a["decision"]["interval"]
    assert 0.0 <= low <= draft_a["decision"]["p_fail"] <= high <= 1.0


def test_high_risk_evidence_maps_to_hold_and_clean_maps_to_ship() -> None:
    risky_items = [
        EvidenceItem(
            id="ev_01",
            signal="test_results",
            value={"pass_rate": 0.82, "newly_failing": 4},
            direction="risky",
            reliability=0.90,
            contribution=0.0,
            provenance=EvidenceProvenance(
                source="synthetic:test_results",
                fetched_at="2026-12-05T10:00:00Z",
                synthetic=True,
            ),
        ),
        EvidenceItem(
            id="ev_02",
            signal="dependency_risk",
            value={"changed_deps": 2, "known_vulns": 2},
            direction="risky",
            reliability=0.90,
            contribution=0.0,
            provenance=EvidenceProvenance(
                source="synthetic:dependency_risk",
                fetched_at="2026-12-05T10:00:00Z",
                synthetic=True,
            ),
        ),
        EvidenceItem(
            id="ev_03",
            signal="static_analysis",
            value={"new_warnings": 5, "critical_findings": 1},
            direction="risky",
            reliability=0.85,
            contribution=0.0,
            provenance=EvidenceProvenance(
                source="synthetic:static_analysis",
                fetched_at="2026-12-05T10:00:00Z",
                synthetic=True,
            ),
        ),
        EvidenceItem(
            id="ev_04",
            signal="diff_risk",
            value={"lines_changed": 600, "fragile_module_churn": 0.8, "has_migration": True},
            direction="risky",
            reliability=0.85,
            contribution=0.0,
            provenance=EvidenceProvenance(
                source="synthetic:diff_risk",
                fetched_at="2026-12-05T10:00:00Z",
                synthetic=True,
            ),
        ),
    ]
    hold_draft = evaluate_release(
        release_id="synthetic/repo#PR-risk@aaaaaaa",
        timestamp="2026-12-05T10:00:00Z",
        trace_id="tr_000004",
        evidence=risky_items,
    )
    assert hold_draft["decision"]["label"] == "HOLD"
    assert hold_draft["decision"]["p_fail"] >= 0.50

    clean_items = [
        EvidenceItem(
            id="ev_01",
            signal="test_results",
            value={"pass_rate": 1.0, "newly_failing": 0, "flaky_rate": 0.0},
            direction="safe",
            reliability=0.90,
            contribution=0.0,
            provenance=EvidenceProvenance(
                source="synthetic:test_results",
                fetched_at="2026-12-05T10:00:00Z",
                synthetic=True,
            ),
        ),
        EvidenceItem(
            id="ev_02",
            signal="coverage",
            value={"line_delta": 0.04, "touched_module_coverage": 0.92},
            direction="safe",
            reliability=0.85,
            contribution=0.0,
            provenance=EvidenceProvenance(
                source="synthetic:coverage",
                fetched_at="2026-12-05T10:00:00Z",
                synthetic=True,
            ),
        ),
        EvidenceItem(
            id="ev_03",
            signal="static_analysis",
            value={"new_warnings": 0, "critical_findings": 0},
            direction="safe",
            reliability=0.85,
            contribution=0.0,
            provenance=EvidenceProvenance(
                source="synthetic:static_analysis",
                fetched_at="2026-12-05T10:00:00Z",
                synthetic=True,
            ),
        ),
        EvidenceItem(
            id="ev_04",
            signal="diff_risk",
            value={"lines_changed": 40, "fragile_module_churn": 0.05, "has_migration": False},
            direction="safe",
            reliability=0.85,
            contribution=0.0,
            provenance=EvidenceProvenance(
                source="synthetic:diff_risk",
                fetched_at="2026-12-05T10:00:00Z",
                synthetic=True,
            ),
        ),
        EvidenceItem(
            id="ev_05",
            signal="dependency_risk",
            value={"changed_deps": 0, "known_vulns": 0},
            direction="safe",
            reliability=0.90,
            contribution=0.0,
            provenance=EvidenceProvenance(
                source="synthetic:dependency_risk",
                fetched_at="2026-12-05T10:00:00Z",
                synthetic=True,
            ),
        ),
        EvidenceItem(
            id="ev_06",
            signal="review_signals",
            value={"approvals": 3, "review_minutes": 45, "unresolved_comments": 0},
            direction="safe",
            reliability=0.85,
            contribution=0.0,
            provenance=EvidenceProvenance(
                source="synthetic:review_signals",
                fetched_at="2026-12-05T10:00:00Z",
                synthetic=True,
            ),
        ),
    ]
    ship_draft = evaluate_release(
        release_id="synthetic/repo#PR-clean@bbbbbbb",
        timestamp="2026-12-05T10:00:00Z",
        trace_id="tr_000005",
        evidence=clean_items,
    )
    assert ship_draft["decision"]["label"] == "SHIP"
    assert ship_draft["decision"]["p_fail"] < 0.22
