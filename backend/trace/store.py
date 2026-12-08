"""Append-only SQLite hash-chained audit trace store and chain verifier."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any, Optional

from pydantic import BaseModel, ValidationError

from backend.trace.schema import (
    GENESIS_PREV_HASH,
    AuditTraceRecord,
    TraceAmendmentRecord,
    canonical_json,
    compute_record_hash,
    validate_amendment_json_schema,
    validate_trace_json_schema,
)

DEFAULT_DB_PATH = Path(__file__).resolve().parents[2] / "data" / "panchnama_traces.db"


class VerificationResult(BaseModel):
    """Result of verifying the full hash chain."""

    valid: bool
    checked_count: int
    head_hash: str
    first_broken_seq: Optional[int] = None
    first_broken_trace_id: Optional[str] = None
    first_broken_record_id: Optional[str] = None
    reason: Optional[str] = None


class TraceStore:
    """SQLite-backed append-only hash-chained store for audit traces and amendments."""

    def __init__(self, db_path: str | Path = DEFAULT_DB_PATH) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path, timeout=10.0)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS trace_chain (
                    seq INTEGER PRIMARY KEY AUTOINCREMENT,
                    record_id TEXT NOT NULL UNIQUE,
                    trace_id TEXT NOT NULL,
                    record_type TEXT NOT NULL CHECK (record_type IN ('decision', 'amendment')),
                    prev_hash TEXT NOT NULL,
                    record_hash TEXT NOT NULL UNIQUE,
                    payload_json TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_trace_chain_trace_id ON trace_chain(trace_id)"
            )

    def _get_head_hash(self, conn: sqlite3.Connection) -> str:
        row = conn.execute(
            "SELECT record_hash FROM trace_chain ORDER BY seq DESC LIMIT 1"
        ).fetchone()
        return str(row["record_hash"]) if row is not None else GENESIS_PREV_HASH

    def next_trace_id(self) -> str:
        """Generate the next sequential trace_id (e.g., tr_000001)."""
        with self._connect() as conn:
            row = conn.execute(
                "SELECT COUNT(*) AS cnt FROM trace_chain WHERE record_type = ?",
                ("decision",),
            ).fetchone()
            count = int(row["cnt"]) if row is not None else 0
        return f"tr_{count + 1:06d}"

    def next_amendment_id(self) -> str:
        """Generate the next sequential amendment_id (e.g., am_000001)."""
        with self._connect() as conn:
            row = conn.execute(
                "SELECT COUNT(*) AS cnt FROM trace_chain WHERE record_type = ?",
                ("amendment",),
            ).fetchone()
            count = int(row["cnt"]) if row is not None else 0
        return f"am_{count + 1:06d}"

    def append_decision(self, draft: dict[str, Any]) -> AuditTraceRecord:
        """Seal and append a new decision audit trace record."""
        with self._connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            prev_hash = self._get_head_hash(conn)
            payload = dict(draft)
            payload["prev_hash"] = prev_hash
            payload["record_hash"] = "pending"

            normalized = AuditTraceRecord.model_validate(payload).model_dump(mode="json")
            normalized["record_hash"] = compute_record_hash(prev_hash, normalized)

            record = AuditTraceRecord.model_validate(normalized)
            serialized = record.model_dump(mode="json")
            validate_trace_json_schema(serialized)

            conn.execute(
                """
                INSERT INTO trace_chain (
                    record_id, trace_id, record_type, prev_hash, record_hash, payload_json, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    record.trace_id,
                    record.trace_id,
                    "decision",
                    record.prev_hash,
                    record.record_hash,
                    canonical_json(serialized),
                    record.timestamp,
                ),
            )
            conn.commit()
            return record

    def append_amendment(self, draft: dict[str, Any]) -> TraceAmendmentRecord:
        """Append a linked outcome/attribution amendment without mutating the original trace."""
        with self._connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            trace_id = str(draft.get("trace_id", ""))
            parent = conn.execute(
                "SELECT 1 FROM trace_chain WHERE trace_id = ? AND record_type = ? LIMIT 1",
                (trace_id, "decision"),
            ).fetchone()
            if parent is None:
                raise ValueError(f"Cannot amend unknown trace_id: {trace_id}")

            prev_hash = self._get_head_hash(conn)
            payload = dict(draft)
            payload["prev_hash"] = prev_hash
            payload["record_hash"] = "pending"

            normalized = TraceAmendmentRecord.model_validate(payload).model_dump(
                mode="json"
            )
            normalized["record_hash"] = compute_record_hash(prev_hash, normalized)

            amendment = TraceAmendmentRecord.model_validate(normalized)
            serialized = amendment.model_dump(mode="json")
            validate_amendment_json_schema(serialized)

            conn.execute(
                """
                INSERT INTO trace_chain (
                    record_id, trace_id, record_type, prev_hash, record_hash, payload_json, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    amendment.amendment_id,
                    amendment.trace_id,
                    "amendment",
                    amendment.prev_hash,
                    amendment.record_hash,
                    canonical_json(serialized),
                    amendment.timestamp,
                ),
            )
            conn.commit()
            return amendment

    def get_trace_bundle(self, trace_id: str) -> Optional[dict[str, Any]]:
        """Fetch the original immutable decision trace plus any linked amendments."""
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT seq, record_id, record_type, payload_json
                FROM trace_chain
                WHERE trace_id = ?
                ORDER BY seq ASC
                """,
                (trace_id,),
            ).fetchall()

        if not rows:
            return None

        decision_payload: Optional[dict[str, Any]] = None
        amendments: list[dict[str, Any]] = []
        latest_outcome: Optional[dict[str, Any]] = None
        latest_attribution: Optional[dict[str, Any]] = None

        for row in rows:
            parsed = json.loads(row["payload_json"])
            if row["record_type"] == "decision":
                decision_payload = parsed
            else:
                amendments.append(parsed)
                if parsed.get("outcome") is not None:
                    latest_outcome = parsed["outcome"]
                if parsed.get("attribution") is not None:
                    latest_attribution = parsed["attribution"]

        if decision_payload is None:
            return None

        return {
            "trace": decision_payload,
            "amendments": amendments,
            "latest_outcome": latest_outcome,
            "latest_attribution": latest_attribution,
        }

    def reset(self) -> None:
        """Clear all stored trace chain records (for clean demo replay resets)."""
        with self._connect() as conn:
            conn.execute("DELETE FROM trace_chain")
            conn.execute("DELETE FROM sqlite_sequence WHERE name = 'trace_chain'")
            conn.commit()

    def list_traces(self, limit: int = 50) -> list[dict[str, Any]]:
        """List stored decision traces in reverse chronological order."""
        safe_limit = max(1, min(limit, 500))
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT trace_id, payload_json
                FROM trace_chain
                WHERE record_type = ?
                ORDER BY seq DESC
                LIMIT ?
                """,
                ("decision", safe_limit),
            ).fetchall()

        results: list[dict[str, Any]] = []
        for row in rows:
            bundle = self.get_trace_bundle(str(row["trace_id"]))
            if bundle is not None:
                results.append(bundle)
        return results

    def verify_chain(self) -> VerificationResult:
        """Recompute hashes sequentially and return the first broken link, if any."""
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT seq, record_id, trace_id, record_type, prev_hash, record_hash, payload_json
                FROM trace_chain
                ORDER BY seq ASC
                """
            ).fetchall()

        expected_prev_hash = GENESIS_PREV_HASH
        checked = 0

        for row in rows:
            seq = int(row["seq"])
            record_id = str(row["record_id"])
            trace_id = str(row["trace_id"])
            record_type = str(row["record_type"])
            row_prev_hash = str(row["prev_hash"])
            row_record_hash = str(row["record_hash"])

            if row_prev_hash != expected_prev_hash:
                return VerificationResult(
                    valid=False,
                    checked_count=checked,
                    head_hash=expected_prev_hash,
                    first_broken_seq=seq,
                    first_broken_trace_id=trace_id,
                    first_broken_record_id=record_id,
                    reason="prev_hash_mismatch",
                )

            try:
                payload = json.loads(row["payload_json"])
                if record_type == "decision":
                    AuditTraceRecord.model_validate(payload)
                    validate_trace_json_schema(payload)
                elif record_type == "amendment":
                    TraceAmendmentRecord.model_validate(payload)
                    validate_amendment_json_schema(payload)
                else:
                    raise ValueError(f"Unknown record_type: {record_type}")
            except (json.JSONDecodeError, ValidationError, ValueError, Exception):
                return VerificationResult(
                    valid=False,
                    checked_count=checked,
                    head_hash=expected_prev_hash,
                    first_broken_seq=seq,
                    first_broken_trace_id=trace_id,
                    first_broken_record_id=record_id,
                    reason="invalid_payload_schema",
                )

            if (
                payload.get("prev_hash") != row_prev_hash
                or payload.get("record_hash") != row_record_hash
                or payload.get("trace_id") != trace_id
            ):
                return VerificationResult(
                    valid=False,
                    checked_count=checked,
                    head_hash=expected_prev_hash,
                    first_broken_seq=seq,
                    first_broken_trace_id=trace_id,
                    first_broken_record_id=record_id,
                    reason="envelope_mismatch",
                )

            recomputed_hash = compute_record_hash(row_prev_hash, payload)
            if recomputed_hash != row_record_hash:
                return VerificationResult(
                    valid=False,
                    checked_count=checked,
                    head_hash=expected_prev_hash,
                    first_broken_seq=seq,
                    first_broken_trace_id=trace_id,
                    first_broken_record_id=record_id,
                    reason="record_hash_mismatch",
                )

            expected_prev_hash = row_record_hash
            checked += 1

        return VerificationResult(
            valid=True,
            checked_count=checked,
            head_hash=expected_prev_hash,
        )
