"""Tests for PRD Section 9 audit trace Pydantic models and JSON Schema validation."""

from __future__ import annotations

import pytest
from jsonschema import ValidationError as JsonSchemaValidationError
from pydantic import ValidationError

from backend.trace.schema import (
    AUDIT_TRACE_JSON_SCHEMA,
    GENESIS_PREV_HASH,
    AuditTraceRecord,
    TraceAmendmentRecord,
    canonical_json,
    compute_record_hash,
    validate_amendment_json_schema,
    validate_trace_json_schema,
)


def _prd_example_without_hash() -> dict:
    return {
        "trace_id": "tr_000123",
        "release_id": "owner/repo#PR-4821@a1b2c3d",
        "timestamp": "2026-12-05T10:30:00Z",
        "evidence": [
            {
                "id": "ev_01",
                "signal": "test_results",
                "value": {"pass_rate": 0.99, "newly_failing": 0},
                "direction": "safe",
                "reliability": 0.62,
                "contribution": -0.35,
                "provenance": {
                    "source": "ci",
                    "run_id": "98765",
                    "fetched_at": "2026-12-05T10:28:00Z",
                },
            }
        ],
        "conflicts": [
            {
                "items": ["ev_01", "ev_04"],
                "description": "Tests green vs high-risk diff in fragile module",
                "effect_on_uncertainty": "+0.08",
            }
        ],
        "missing_evidence": [
            {
                "signal": "integration_tests",
                "voi_rank": 1,
                "expected_uncertainty_reduction": 0.14,
            }
        ],
        "policies": [
            {"id": "no_critical_vuln", "result": "pass"},
            {"id": "migration_two_approvals", "result": "fail", "type": "hard"},
        ],
        "decision": {
            "label": "HOLD",
            "p_fail": 0.41,
            "interval": [0.28, 0.56],
            "reasoning_path": [
                "ev_04 raised risk",
                "policy migration_two_approvals failed",
            ],
        },
        "counterfactual": "Decision would flip to SHIP_WITH_CANARY if a second approval were recorded.",
        "outcome": None,
        "attribution": None,
        "prev_hash": GENESIS_PREV_HASH,
    }


def test_prd_section_9_example_validates_and_hashes() -> None:
    payload = _prd_example_without_hash()
    payload["record_hash"] = compute_record_hash(GENESIS_PREV_HASH, payload)

    record = AuditTraceRecord.model_validate(payload)
    dumped = record.model_dump(mode="json")

    validate_trace_json_schema(dumped)
    assert record.trace_id == "tr_000123"
    assert record.decision.label == "HOLD"
    assert len(record.record_hash) == 64
    assert "properties" in AUDIT_TRACE_JSON_SCHEMA


def test_canonical_json_key_order_is_deterministic() -> None:
    a = {"b": 2, "a": {"y": 1, "x": 0}}
    b = {"a": {"x": 0, "y": 1}, "b": 2}
    assert canonical_json(a) == canonical_json(b)
    assert compute_record_hash("abc", a) == compute_record_hash("abc", b)


def test_invalid_decision_label_and_interval_rejected() -> None:
    payload = _prd_example_without_hash()
    payload["decision"]["label"] = "FORCE_SHIP"
    payload["record_hash"] = "deadbeef"

    with pytest.raises(ValidationError):
        AuditTraceRecord.model_validate(payload)
    with pytest.raises(JsonSchemaValidationError):
        validate_trace_json_schema(payload)

    bad_interval = _prd_example_without_hash()
    bad_interval["decision"]["interval"] = [0.7, 0.2]
    bad_interval["record_hash"] = "deadbeef"
    with pytest.raises(ValidationError):
        AuditTraceRecord.model_validate(bad_interval)


def test_amendment_schema_requires_outcome_or_attribution() -> None:
    empty_amendment = {
        "amendment_id": "am_000001",
        "trace_id": "tr_000123",
        "timestamp": "2026-12-05T12:00:00Z",
        "outcome": None,
        "attribution": None,
        "prev_hash": GENESIS_PREV_HASH,
        "record_hash": "abc",
    }
    with pytest.raises(ValidationError):
        TraceAmendmentRecord.model_validate(empty_amendment)

    valid_amendment = {
        "amendment_id": "am_000001",
        "trace_id": "tr_000123",
        "timestamp": "2026-12-05T12:00:00Z",
        "outcome": {
            "status": "BAD",
            "kind": "rollback",
            "recorded_at": "2026-12-05T12:00:00Z",
            "synthetic": True,
        },
        "attribution": None,
        "prev_hash": GENESIS_PREV_HASH,
    }
    valid_amendment["record_hash"] = compute_record_hash(
        GENESIS_PREV_HASH, valid_amendment
    )
    model = TraceAmendmentRecord.model_validate(valid_amendment)
    validate_amendment_json_schema(model.model_dump(mode="json"))
