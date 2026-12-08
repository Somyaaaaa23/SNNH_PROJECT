"""Audit trace Pydantic models, canonical JSON hashing, and JSON Schema validation.

Implements the audit trace schema defined in PRD Section 9 and hash-chain
specification from PRD Section 7.7.
"""

from __future__ import annotations

import hashlib
import json
from datetime import datetime
from typing import Any, Literal, Optional

import jsonschema
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

DecisionLabel = Literal["SHIP", "SHIP_WITH_CANARY", "HOLD", "NEED_MORE_EVIDENCE"]
EvidenceDirection = Literal["safe", "risky", "neutral"]
PolicyOutcome = Literal["pass", "fail"]
PolicyType = Literal["hard", "soft"]
OutcomeStatus = Literal["GOOD", "BAD"]
AttributionCause = Literal[
    "SOURCE_UNRELIABLE",
    "MISSING_EVIDENCE",
    "POLICY_GAP",
    "MISCALIBRATION",
    "UNFORESEEABLE",
]

GENESIS_PREV_HASH = "0" * 64


def _validate_iso_timestamp(value: str) -> str:
    """Validate that a string is a valid ISO-8601 timestamp."""
    normalized = value.replace("Z", "+00:00")
    datetime.fromisoformat(normalized)
    return value


class EvidenceProvenance(BaseModel):
    """Source metadata for a single evidence item."""

    model_config = ConfigDict(extra="allow")

    source: str = Field(..., min_length=1)
    fetched_at: str = Field(..., min_length=1)
    run_id: Optional[str] = None
    version: Optional[str] = None
    fetch_method: Optional[str] = None
    synthetic: bool = False
    degraded: bool = False

    @field_validator("fetched_at")
    @classmethod
    def check_fetched_at(cls, v: str) -> str:
        return _validate_iso_timestamp(v)


class EvidenceItem(BaseModel):
    """Normalized signal about a release with provenance and contribution."""

    model_config = ConfigDict(extra="forbid")

    id: str = Field(..., min_length=1)
    signal: str = Field(..., min_length=1)
    value: dict[str, Any]
    direction: EvidenceDirection
    reliability: float = Field(..., ge=0.0, le=1.0)
    contribution: float
    provenance: EvidenceProvenance


class ConflictItem(BaseModel):
    """Recorded conflict between opposing evidence items."""

    model_config = ConfigDict(extra="forbid")

    items: list[str] = Field(..., min_length=2)
    description: str = Field(..., min_length=1)
    effect_on_uncertainty: str | float


class MissingEvidenceItem(BaseModel):
    """Absent or stale signal ranked by expected Value of Information."""

    model_config = ConfigDict(extra="forbid")

    signal: str = Field(..., min_length=1)
    voi_rank: int = Field(..., ge=1)
    expected_uncertainty_reduction: float = Field(..., ge=0.0, le=1.0)


class PolicyResult(BaseModel):
    """Result of evaluating a declarative policy rule."""

    model_config = ConfigDict(extra="forbid")

    id: str = Field(..., min_length=1)
    result: PolicyOutcome
    type: Optional[PolicyType] = None


class DecisionRecord(BaseModel):
    """Decision output, failure probability, interval, and reasoning steps."""

    model_config = ConfigDict(extra="forbid")

    label: DecisionLabel
    p_fail: float = Field(..., ge=0.0, le=1.0)
    interval: tuple[float, float]
    reasoning_path: list[str] = Field(default_factory=list)

    @field_validator("interval")
    @classmethod
    def check_interval(cls, v: tuple[float, float]) -> tuple[float, float]:
        low, high = v
        if not (0.0 <= low <= high <= 1.0):
            raise ValueError("interval must satisfy 0.0 <= low <= high <= 1.0")
        return v


class OutcomeRecord(BaseModel):
    """Observed post-release outcome attached via an amendment record."""

    model_config = ConfigDict(extra="forbid")

    status: OutcomeStatus
    kind: str = Field(..., min_length=1)
    recorded_at: str = Field(..., min_length=1)
    details: Optional[str] = None
    synthetic: bool = False

    @field_validator("recorded_at")
    @classmethod
    def check_recorded_at(cls, v: str) -> str:
        return _validate_iso_timestamp(v)


class SuspectItem(BaseModel):
    """Ranked error attribution suspect."""

    model_config = ConfigDict(extra="forbid")

    cause: AttributionCause
    target: Optional[str] = None
    score: float = Field(..., ge=0.0, le=1.0)
    reason: str = Field(..., min_length=1)


class AttributionRecord(BaseModel):
    """Post-outcome error attribution attached via an amendment record."""

    model_config = ConfigDict(extra="forbid")

    primary_cause: AttributionCause
    suspects: list[SuspectItem] = Field(default_factory=list)
    recorded_at: str = Field(..., min_length=1)

    @field_validator("recorded_at")
    @classmethod
    def check_recorded_at(cls, v: str) -> str:
        return _validate_iso_timestamp(v)


class AuditTraceRecord(BaseModel):
    """Primary audit trace record matching PRD Section 9."""

    model_config = ConfigDict(extra="forbid")

    trace_id: str = Field(..., min_length=1)
    release_id: str = Field(..., min_length=1)
    timestamp: str = Field(..., min_length=1)
    evidence: list[EvidenceItem]
    conflicts: list[ConflictItem] = Field(default_factory=list)
    missing_evidence: list[MissingEvidenceItem] = Field(default_factory=list)
    policies: list[PolicyResult] = Field(default_factory=list)
    decision: DecisionRecord
    counterfactual: Optional[str] = None
    outcome: Optional[OutcomeRecord] = None
    attribution: Optional[AttributionRecord] = None
    prev_hash: str = Field(..., min_length=1)
    record_hash: str = Field(..., min_length=1)

    @field_validator("timestamp")
    @classmethod
    def check_timestamp(cls, v: str) -> str:
        return _validate_iso_timestamp(v)


class TraceAmendmentRecord(BaseModel):
    """Appended follow-up record linking outcome/attribution without mutating the original."""

    model_config = ConfigDict(extra="forbid")

    amendment_id: str = Field(..., min_length=1)
    trace_id: str = Field(..., min_length=1)
    timestamp: str = Field(..., min_length=1)
    outcome: Optional[OutcomeRecord] = None
    attribution: Optional[AttributionRecord] = None
    prev_hash: str = Field(..., min_length=1)
    record_hash: str = Field(..., min_length=1)

    @field_validator("timestamp")
    @classmethod
    def check_timestamp(cls, v: str) -> str:
        return _validate_iso_timestamp(v)

    @model_validator(mode="after")
    def require_outcome_or_attribution(self) -> "TraceAmendmentRecord":
        if self.outcome is None and self.attribution is None:
            raise ValueError("Amendment record must specify outcome or attribution")
        return self


AUDIT_TRACE_JSON_SCHEMA: dict[str, Any] = AuditTraceRecord.model_json_schema()
TRACE_AMENDMENT_JSON_SCHEMA: dict[str, Any] = TraceAmendmentRecord.model_json_schema()


def canonical_json(data: dict[str, Any]) -> str:
    """Serialize a dict deterministically for hashing."""
    return json.dumps(data, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def compute_record_hash(prev_hash: str, record_without_hash: dict[str, Any]) -> str:
    """Compute SHA-256(prev_hash || canonical_json(record_without_hash))."""
    payload = dict(record_without_hash)
    payload.pop("record_hash", None)
    digest_input = f"{prev_hash}{canonical_json(payload)}".encode("utf-8")
    return hashlib.sha256(digest_input).hexdigest()


def validate_trace_json_schema(payload: dict[str, Any]) -> None:
    """Validate a raw dict against the exported AuditTraceRecord JSON Schema."""
    jsonschema.validate(instance=payload, schema=AUDIT_TRACE_JSON_SCHEMA)


def validate_amendment_json_schema(payload: dict[str, Any]) -> None:
    """Validate a raw dict against the exported TraceAmendmentRecord JSON Schema."""
    jsonschema.validate(instance=payload, schema=TRACE_AMENDMENT_JSON_SCHEMA)
