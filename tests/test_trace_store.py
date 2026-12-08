"""Tests for the SQLite hash-chained trace store, amendment linking, and tamper verifier."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

import pytest

from backend.trace.schema import GENESIS_PREV_HASH
from backend.trace.store import TraceStore
from backend.trace.verify import main as verify_cli_main


def _sample_decision_draft(trace_id: str, release_id: str, p_fail: float) -> dict:
    return {
        "trace_id": trace_id,
        "release_id": release_id,
        "timestamp": "2026-12-05T10:30:00Z",
        "evidence": [
            {
                "id": "ev_01",
                "signal": "test_results",
                "value": {"pass_rate": 0.99, "newly_failing": 0},
                "direction": "safe",
                "reliability": 0.80,
                "contribution": -0.45,
                "provenance": {
                    "source": "synthetic:test_results",
                    "fetched_at": "2026-12-05T10:29:00Z",
                    "synthetic": True,
                },
            }
        ],
        "conflicts": [],
        "missing_evidence": [],
        "policies": [],
        "decision": {
            "label": "SHIP" if p_fail < 0.25 else "HOLD",
            "p_fail": p_fail,
            "interval": [max(0.0, p_fail - 0.1), min(1.0, p_fail + 0.1)],
            "reasoning_path": ["synthetic test_results contributed -0.45"],
        },
        "counterfactual": None,
        "outcome": None,
        "attribution": None,
    }


def test_chain_appends_and_verifies_cleanly(tmp_path: Path) -> None:
    db_path = tmp_path / "traces.db"
    store = TraceStore(db_path=db_path)

    tr1 = store.append_decision(
        _sample_decision_draft("tr_000001", "synthetic/repo#PR-1@aaa1111", 0.12)
    )
    tr2 = store.append_decision(
        _sample_decision_draft("tr_000002", "synthetic/repo#PR-2@bbb2222", 0.55)
    )

    assert tr1.prev_hash == GENESIS_PREV_HASH
    assert tr2.prev_hash == tr1.record_hash

    verification = store.verify_chain()
    assert verification.valid is True
    assert verification.checked_count == 2
    assert verification.head_hash == tr2.record_hash
    assert verification.first_broken_seq is None


def test_amendment_appends_without_mutating_original_record(tmp_path: Path) -> None:
    db_path = tmp_path / "traces.db"
    store = TraceStore(db_path=db_path)

    original = store.append_decision(
        _sample_decision_draft("tr_000001", "synthetic/repo#PR-1@aaa1111", 0.15)
    )
    amendment = store.append_amendment(
        {
            "amendment_id": "am_000001",
            "trace_id": "tr_000001",
            "timestamp": "2026-12-05T14:00:00Z",
            "outcome": {
                "status": "BAD",
                "kind": "rollback",
                "recorded_at": "2026-12-05T14:00:00Z",
                "details": "Synthetic post-release rollback",
                "synthetic": True,
            },
            "attribution": {
                "primary_cause": "SOURCE_UNRELIABLE",
                "suspects": [
                    {
                        "cause": "SOURCE_UNRELIABLE",
                        "target": "test_results",
                        "score": 0.85,
                        "reason": "Suite reported green despite failure",
                    }
                ],
                "recorded_at": "2026-12-05T14:00:00Z",
            },
        }
    )

    assert amendment.prev_hash == original.record_hash
    bundle = store.get_trace_bundle("tr_000001")
    assert bundle is not None
    # Original trace stays unmutated with outcome/attribution still null
    assert bundle["trace"]["outcome"] is None
    assert bundle["trace"]["attribution"] is None
    assert bundle["trace"]["record_hash"] == original.record_hash
    assert len(bundle["amendments"]) == 1
    assert bundle["latest_outcome"]["status"] == "BAD"
    assert bundle["latest_attribution"]["primary_cause"] == "SOURCE_UNRELIABLE"

    verification = store.verify_chain()
    assert verification.valid is True
    assert verification.checked_count == 2


def test_amending_missing_trace_raises(tmp_path: Path) -> None:
    store = TraceStore(db_path=tmp_path / "traces.db")
    with pytest.raises(ValueError):
        store.append_amendment(
            {
                "amendment_id": "am_000001",
                "trace_id": "tr_999999",
                "timestamp": "2026-12-05T14:00:00Z",
                "outcome": {
                    "status": "GOOD",
                    "kind": "clean",
                    "recorded_at": "2026-12-05T14:00:00Z",
                    "synthetic": True,
                },
            }
        )


def test_tamper_detection_reports_first_broken_link(tmp_path: Path) -> None:
    db_path = tmp_path / "traces.db"
    store = TraceStore(db_path=db_path)

    store.append_decision(
        _sample_decision_draft("tr_000001", "synthetic/repo#PR-1@aaa1111", 0.12)
    )
    store.append_decision(
        _sample_decision_draft("tr_000002", "synthetic/repo#PR-2@bbb2222", 0.45)
    )
    store.append_decision(
        _sample_decision_draft("tr_000003", "synthetic/repo#PR-3@ccc3333", 0.72)
    )

    # Directly tamper with the second record's p_fail inside SQLite payload_json
    with sqlite3.connect(db_path) as conn:
        row = conn.execute(
            "SELECT payload_json FROM trace_chain WHERE trace_id = ?", ("tr_000002",)
        ).fetchone()
        payload = json.loads(row[0])
        payload["decision"]["p_fail"] = 0.01
        payload["decision"]["label"] = "SHIP"
        conn.execute(
            "UPDATE trace_chain SET payload_json = ? WHERE trace_id = ?",
            (json.dumps(payload), "tr_000002"),
        )
        conn.commit()

    verification = store.verify_chain()
    assert verification.valid is False
    assert verification.checked_count == 1
    assert verification.first_broken_seq == 2
    assert verification.first_broken_trace_id == "tr_000002"
    assert verification.reason == "record_hash_mismatch"

    # CLI verifier exits non-zero when chain is tampered
    assert verify_cli_main(["--db", str(db_path)]) == 1
