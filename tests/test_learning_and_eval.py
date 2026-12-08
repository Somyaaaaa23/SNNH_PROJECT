"""Tests for Error Attribution, Beta Reliability Learning, Drift Detection, and Eval Metrics."""

from __future__ import annotations

from pathlib import Path

from backend.decision.core import evaluate_release
from backend.learning.updater import LearningStore
from backend.outcomes.ingestor import apply_outcome_amendment, simulate_synthetic_outcome
from backend.outcomes.synthetic import generate_synthetic_replay
from backend.trace.schema import OutcomeRecord
from backend.trace.store import TraceStore
from eval.metrics import evaluate_replay_bundles


def test_drift_detection_and_beta_learning_from_degraded_replay(tmp_path: Path) -> None:
    db_path = tmp_path / "learning_test.db"
    store = TraceStore(db_path=db_path)
    learning = LearningStore(db_path=db_path)

    initial_test_rel = learning.get_reliability_map()["test_results"]

    replay = generate_synthetic_replay(
        seed=21, count=12, degrade_source="test_results", degrade_after=4
    )
    for cand in replay:
        trace_id = store.next_trace_id()
        draft = evaluate_release(
            release_id=cand.release_id,
            timestamp=cand.timestamp,
            trace_id=trace_id,
            evidence=cand.evidence,
            reliability_overrides=learning.get_reliability_map(),
            calibrator_fn=learning.get_calibrator_fn(),
        )
        record = store.append_decision(draft)
        outcome = simulate_synthetic_outcome(cand, record)
        apply_outcome_amendment(store, learning, trace_id, outcome)

    assert store.verify_chain().valid is True

    sources = {s.signal: s for s in learning.get_all_sources()}
    # After degraded test_results caused misses, its reliability should adjust and track outcomes.
    assert sources["test_results"].total_outcomes == 12
    assert sources["test_results"].reliability != initial_test_rel

    bundles = store.list_traces(limit=20)
    summary = evaluate_replay_bundles(bundles)
    assert summary["resolved_count"] == 12
    assert summary["ece"] is not None
    assert summary["brier"] is not None


def test_forced_bad_outcomes_on_safe_test_results_triggers_drift_alert(
    tmp_path: Path,
) -> None:
    db_path = tmp_path / "drift_test.db"
    store = TraceStore(db_path=db_path)
    learning = LearningStore(db_path=db_path)

    replay = generate_synthetic_replay(
        seed=10, count=6, degrade_source="test_results", degrade_after=0
    )
    for cand in replay:
        trace_id = store.next_trace_id()
        draft = evaluate_release(
            release_id=cand.release_id,
            timestamp=cand.timestamp,
            trace_id=trace_id,
            evidence=cand.evidence,
            reliability_overrides=learning.get_reliability_map(),
        )
        store.append_decision(draft)
        bad_outcome = OutcomeRecord(
            status="BAD",
            kind="rollback",
            recorded_at="2026-12-06T12:00:00Z",
            details="Synthetic forced BAD outcome to verify drift detection",
            synthetic=True,
        )
        res = apply_outcome_amendment(store, learning, trace_id, bad_outcome)
        if draft["decision"]["label"] != "HOLD":
            assert res["attribution"] is not None

    sources = {s.signal: s for s in learning.get_all_sources()}
    assert sources["test_results"].drift_alert is True
    assert sources["test_results"].rolling_agreement == 0.0
