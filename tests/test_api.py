"""End-to-end API tests for Panchnama FastAPI endpoints."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from backend.api.main import create_app


def test_health_and_security_headers(tmp_path: Path) -> None:
    app = create_app(db_path=tmp_path / "api_test.db")
    client = TestClient(app)

    resp = client.get("/api/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"
    assert resp.headers["X-Content-Type-Options"] == "nosniff"
    assert resp.headers["X-Frame-Options"] == "DENY"
    assert resp.headers["Cache-Control"] == "no-store"


def test_generate_synthetic_decision_graph_and_outcome(tmp_path: Path) -> None:
    app = create_app(db_path=tmp_path / "api_test.db")
    client = TestClient(app)

    create_resp = client.post(
        "/api/decisions/synthetic",
        json={"seed": 42, "release_index": 0},
    )
    assert create_resp.status_code == 200
    created = create_resp.json()
    trace = created["trace"]
    assert trace["trace_id"] == "tr_000001"
    assert created["synthetic_metadata"]["synthetic"] is True
    assert len(trace["evidence"]) == 6
    assert "nodes" in created["graph"]

    graph_resp = client.get(f"/api/traces/{trace['trace_id']}/graph")
    assert graph_resp.status_code == 200
    assert len(graph_resp.json()["nodes"]) >= 6

    outcome_resp = client.post(
        f"/api/traces/{trace['trace_id']}/outcome",
        json={"status": "BAD", "kind": "rollback", "details": "Test rollback"},
    )
    assert outcome_resp.status_code == 200
    assert outcome_resp.json()["outcome"]["status"] == "BAD"
    assert outcome_resp.json()["bundle"]["latest_outcome"]["kind"] == "rollback"

    verify_resp = client.get("/api/traces/verify")
    assert verify_resp.status_code == 200
    assert verify_resp.json()["valid"] is True
    assert verify_resp.json()["checked_count"] == 2


def test_full_replay_sources_eval_and_tamper_demo(tmp_path: Path) -> None:
    app = create_app(db_path=tmp_path / "api_replay.db")
    client = TestClient(app)

    replay_resp = client.post(
        "/api/replay/run",
        json={
            "seed": 42,
            "count": 8,
            "degrade_source": "test_results",
            "degrade_after": 4,
            "reset_before": True,
        },
    )
    assert replay_resp.status_code == 200
    body = replay_resp.json()
    assert body["count"] == 8
    assert body["verification"]["valid"] is True
    assert body["eval_summary"]["resolved_count"] == 8
    assert len(body["sources"]) == 6

    sources_resp = client.get("/api/sources")
    assert sources_resp.status_code == 200
    assert len(sources_resp.json()["sources"]) == 6

    eval_resp = client.get("/api/eval/summary")
    assert eval_resp.status_code == 200
    assert eval_resp.json()["resolved_count"] == 8

    tamper_resp = client.post("/api/traces/tr_000003/tamper-demo")
    assert tamper_resp.status_code == 200
    ver = tamper_resp.json()["verification"]
    assert ver["valid"] is False
    assert ver["first_broken_trace_id"] == "tr_000003"

    reset_resp = client.post("/api/system/reset")
    assert reset_resp.status_code == 200
    assert reset_resp.json()["verification"]["valid"] is True
    assert reset_resp.json()["verification"]["checked_count"] == 0


def test_synthetic_omit_all_signals_returns_need_more_evidence(tmp_path: Path) -> None:
    app = create_app(db_path=tmp_path / "api_test.db")
    client = TestClient(app)

    resp = client.post(
        "/api/decisions/synthetic",
        json={
            "seed": 11,
            "release_index": 0,
            "omit_signals": [
                "test_results",
                "coverage",
                "static_analysis",
                "diff_risk",
                "dependency_risk",
                "review_signals",
            ],
        },
    )
    assert resp.status_code == 200
    trace = resp.json()["trace"]
    assert trace["decision"]["label"] == "NEED_MORE_EVIDENCE"
    assert len(trace["missing_evidence"]) == 6


def test_invalid_trace_id_and_missing_trace_return_clean_errors(tmp_path: Path) -> None:
    app = create_app(db_path=tmp_path / "api_test.db")
    client = TestClient(app)

    bad_resp = client.get("/api/traces/not_a_trace")
    assert bad_resp.status_code == 400

    missing_resp = client.get("/api/traces/tr_999999")
    assert missing_resp.status_code == 404
