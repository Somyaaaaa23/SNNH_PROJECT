"""FastAPI application for Panchnama (full decision, learning, graph, replay & audit API).

TODO(security): Add authentication and per-client rate limiting before exposing
beyond localhost. Currently restricted to local demo usage on 127.0.0.1.
"""

from __future__ import annotations

import json
import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal, Optional

from fastapi import FastAPI, HTTPException, Query, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, ConfigDict, Field, field_validator

from backend.decision.core import build_trace_graph, evaluate_release
from backend.learning.updater import LearningStore
from backend.outcomes.ingestor import apply_outcome_amendment, simulate_synthetic_outcome
from backend.outcomes.synthetic import (
    SYNTHETIC_SIGNALS,
    generate_synthetic_release,
    generate_synthetic_replay,
)
from backend.trace.schema import OutcomeRecord
from backend.trace.store import DEFAULT_DB_PATH, TraceStore
from eval.metrics import evaluate_replay_bundles


class SyntheticDecisionRequest(BaseModel):
    """Input parameters for generating a seeded synthetic release decision."""

    model_config = ConfigDict(extra="forbid")

    seed: int = Field(default=42, ge=0, le=2_147_483_647)
    release_index: int = Field(default=0, ge=0, le=10_000)
    degrade_source: Optional[str] = Field(default=None)
    degrade_after: int = Field(default=5, ge=0, le=10_000)
    omit_signals: list[str] = Field(default_factory=list, max_length=6)

    @field_validator("degrade_source")
    @classmethod
    def validate_degrade_source(cls, v: Optional[str]) -> Optional[str]:
        if v is not None and v not in SYNTHETIC_SIGNALS:
            raise ValueError(f"degrade_source must be one of {SYNTHETIC_SIGNALS}")
        return v

    @field_validator("omit_signals")
    @classmethod
    def validate_omit_signals(cls, v: list[str]) -> list[str]:
        for sig in v:
            if sig not in SYNTHETIC_SIGNALS:
                raise ValueError(
                    f"omit_signals entry '{sig}' must be one of {SYNTHETIC_SIGNALS}"
                )
        return v


class ReplayRunRequest(BaseModel):
    """Input parameters for running a full seeded synthetic replay with outcomes."""

    model_config = ConfigDict(extra="forbid")

    seed: int = Field(default=42, ge=0, le=2_147_483_647)
    count: int = Field(default=10, ge=1, le=50)
    degrade_source: Optional[str] = Field(default="test_results")
    degrade_after: int = Field(default=5, ge=0, le=50)
    reset_before: bool = Field(default=True)

    @field_validator("degrade_source")
    @classmethod
    def validate_degrade_source(cls, v: Optional[str]) -> Optional[str]:
        if v is not None and v not in SYNTHETIC_SIGNALS:
            raise ValueError(f"degrade_source must be one of {SYNTHETIC_SIGNALS}")
        return v


class ManualOutcomeRequest(BaseModel):
    """Submit a post-release outcome for an existing trace."""

    model_config = ConfigDict(extra="forbid")

    status: Literal["GOOD", "BAD"]
    kind: Literal["clean", "rollback", "hotfix", "incident"] = "rollback"
    details: Optional[str] = Field(default=None, max_length=240)


def _validate_trace_id(trace_id: str) -> None:
    if not trace_id.startswith("tr_") or len(trace_id) > 64:
        raise HTTPException(status_code=400, detail="Invalid trace_id format")


def create_app(db_path: str | Path | None = None) -> FastAPI:
    """Create the FastAPI app bound to a specific SQLite trace & learning store."""
    resolved_db = Path(
        db_path or os.environ.get("PANCHNAMA_DB_PATH") or DEFAULT_DB_PATH
    )
    store = TraceStore(db_path=resolved_db)
    learning = LearningStore(db_path=resolved_db)

    application = FastAPI(
        title="Panchnama Audit Engine",
        version="0.2.0",
        description="Self-auditing AI decision engine for software release gating.",
    )
    application.state.store = store
    application.state.learning = learning

    application.add_middleware(
        CORSMiddleware,
        allow_origins=[
            "http://127.0.0.1:5173",
            "http://localhost:5173",
        ],
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type"],
    )

    @application.middleware("http")
    async def add_security_headers(request: Request, call_next) -> Response:
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Cache-Control"] = "no-store"
        response.headers["Permissions-Policy"] = (
            "camera=(), microphone=(), geolocation=()"
        )
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; frame-ancestors 'none'; object-src 'none'"
        )
        return response

    @application.get("/api/health")
    def health() -> dict:
        return {"status": "ok", "engine": "panchnama", "version": "0.2.0"}

    @application.post("/api/decisions/synthetic")
    def create_synthetic_decision(req: SyntheticDecisionRequest) -> dict:
        candidate = generate_synthetic_release(
            seed=req.seed,
            release_index=req.release_index,
            degrade_source=req.degrade_source,
            degrade_after=req.degrade_after,
            omit_signals=req.omit_signals,
        )
        trace_id = store.next_trace_id()
        draft = evaluate_release(
            release_id=candidate.release_id,
            timestamp=candidate.timestamp,
            trace_id=trace_id,
            evidence=candidate.evidence,
            reliability_overrides=learning.get_reliability_map(),
            calibrator_fn=learning.get_calibrator_fn(),
        )
        record = store.append_decision(draft)
        serialized = record.model_dump(mode="json")
        return {
            "trace": serialized,
            "amendments": [],
            "latest_outcome": None,
            "latest_attribution": None,
            "graph": build_trace_graph(serialized),
            "synthetic_metadata": {
                "synthetic": True,
                "seed": candidate.seed,
                "release_index": candidate.release_index,
                "degraded_source": candidate.degraded_source,
                "expected_risk_profile": candidate.expected_risk_profile,
            },
        }

    @application.post("/api/replay/run")
    def run_synthetic_replay(req: ReplayRunRequest) -> dict:
        if req.reset_before:
            store.reset()
            learning.reset()

        replay = generate_synthetic_replay(
            seed=req.seed,
            count=req.count,
            degrade_source=req.degrade_source,
            degrade_after=req.degrade_after,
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

        items = store.list_traces(limit=max(50, req.count))
        return {
            "items": items,
            "count": len(items),
            "sources": [s.model_dump(mode="json") for s in learning.get_all_sources()],
            "eval_summary": evaluate_replay_bundles(store.list_traces(limit=500)),
            "verification": store.verify_chain().model_dump(mode="json"),
        }

    @application.get("/api/traces")
    def list_traces(limit: int = Query(default=50, ge=1, le=500)) -> dict:
        items = store.list_traces(limit=limit)
        return {"items": items, "count": len(items)}

    @application.get("/api/traces/verify")
    def verify_traces() -> dict:
        return store.verify_chain().model_dump(mode="json")

    @application.get("/api/traces/{trace_id}")
    def get_trace(trace_id: str) -> dict:
        _validate_trace_id(trace_id)
        bundle = store.get_trace_bundle(trace_id)
        if bundle is None:
            raise HTTPException(status_code=404, detail="Trace not found")
        return bundle

    @application.get("/api/traces/{trace_id}/graph")
    def get_trace_graph(trace_id: str) -> dict:
        _validate_trace_id(trace_id)
        bundle = store.get_trace_bundle(trace_id)
        if bundle is None:
            raise HTTPException(status_code=404, detail="Trace not found")
        trace_with_outcome = dict(bundle["trace"])
        if bundle["latest_outcome"] is not None:
            trace_with_outcome["outcome"] = bundle["latest_outcome"]
        return build_trace_graph(trace_with_outcome)

    @application.post("/api/traces/{trace_id}/outcome")
    def post_trace_outcome(trace_id: str, req: ManualOutcomeRequest) -> dict:
        _validate_trace_id(trace_id)
        bundle = store.get_trace_bundle(trace_id)
        if bundle is None:
            raise HTTPException(status_code=404, detail="Trace not found")
        recorded_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        outcome = OutcomeRecord(
            status=req.status,
            kind=req.kind,
            recorded_at=recorded_at,
            details=req.details or f"Manual {req.kind} outcome recorded",
            synthetic=True,
        )
        result = apply_outcome_amendment(store, learning, trace_id, outcome)
        return {
            **result,
            "bundle": store.get_trace_bundle(trace_id),
            "eval_summary": evaluate_replay_bundles(store.list_traces(limit=500)),
        }

    @application.post("/api/traces/{trace_id}/tamper-demo")
    def tamper_trace_demo(trace_id: str) -> dict:
        """Demo endpoint that intentionally alters a stored decision payload in SQLite."""
        _validate_trace_id(trace_id)
        with sqlite3.connect(resolved_db, timeout=10.0) as conn:
            row = conn.execute(
                "SELECT payload_json FROM trace_chain WHERE trace_id = ? AND record_type = ?",
                (trace_id, "decision"),
            ).fetchone()
            if row is None:
                raise HTTPException(status_code=404, detail="Trace not found")
            payload = json.loads(row[0])
            payload["decision"]["p_fail"] = 0.01
            payload["decision"]["label"] = "SHIP"
            conn.execute(
                "UPDATE trace_chain SET payload_json = ? WHERE trace_id = ? AND record_type = ?",
                (json.dumps(payload), trace_id, "decision"),
            )
            conn.commit()
        return {
            "tampered_trace_id": trace_id,
            "verification": store.verify_chain().model_dump(mode="json"),
            "items": store.list_traces(limit=100),
        }

    @application.post("/api/system/reset")
    def reset_demo_state() -> dict:
        store.reset()
        learning.reset()
        return {
            "reset": True,
            "verification": store.verify_chain().model_dump(mode="json"),
            "sources": [s.model_dump(mode="json") for s in learning.get_all_sources()],
        }

    @application.get("/api/sources")
    def get_sources() -> dict:
        return {
            "sources": [s.model_dump(mode="json") for s in learning.get_all_sources()]
        }

    @application.get("/api/eval/summary")
    def get_eval_summary() -> dict:
        return evaluate_replay_bundles(store.list_traces(limit=500))

    return application


app = create_app()
