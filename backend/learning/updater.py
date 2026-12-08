"""Per-source Beta reliability learning, Platt calibration, and drift detection (PRD Section 7.10)."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Callable, Optional

import numpy as np
from pydantic import BaseModel
from sklearn.linear_model import LogisticRegression

from backend.decision.core import PRIOR_LOG_ODDS, sigmoid
from backend.outcomes.synthetic import BASE_RELIABILITY, SYNTHETIC_SIGNALS
from backend.trace.schema import AttributionRecord, AuditTraceRecord, OutcomeRecord
from backend.trace.store import DEFAULT_DB_PATH

DRIFT_WINDOW = 5
DRIFT_AGREEMENT_THRESHOLD = 0.50


class SourceState(BaseModel):
    """Persisted Beta posterior and drift state for a single evidence source."""

    signal: str
    alpha: float
    beta: float
    reliability: float
    total_outcomes: int
    recent_agreements: list[int]
    rolling_agreement: Optional[float] = None
    drift_alert: bool = False
    blame_count: int = 0


class LearningStore:
    """SQLite-persisted Beta reliability state, outcome log for calibration, and drift detector."""

    def __init__(self, db_path: str | Path = DEFAULT_DB_PATH) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_tables()
        self._ensure_defaults()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path, timeout=10.0)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_tables(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS source_reliability (
                    signal TEXT PRIMARY KEY,
                    alpha REAL NOT NULL,
                    beta REAL NOT NULL,
                    total_outcomes INTEGER NOT NULL DEFAULT 0,
                    recent_agreements_json TEXT NOT NULL DEFAULT '[]',
                    drift_alert INTEGER NOT NULL DEFAULT 0,
                    blame_count INTEGER NOT NULL DEFAULT 0
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS calibration_samples (
                    trace_id TEXT PRIMARY KEY,
                    raw_log_odds REAL NOT NULL,
                    outcome_y INTEGER NOT NULL
                )
                """
            )

    def _ensure_defaults(self) -> None:
        with self._connect() as conn:
            for sig in SYNTHETIC_SIGNALS:
                prior_mean = BASE_RELIABILITY.get(sig, 0.75)
                alpha0 = round(prior_mean * 10.0, 4)
                beta0 = round((1.0 - prior_mean) * 10.0, 4)
                conn.execute(
                    """
                    INSERT OR IGNORE INTO source_reliability (
                        signal, alpha, beta, total_outcomes, recent_agreements_json, drift_alert, blame_count
                    ) VALUES (?, ?, ?, 0, '[]', 0, 0)
                    """,
                    (sig, alpha0, beta0),
                )
            conn.commit()

    def reset(self) -> None:
        """Reset learned reliability and calibration samples back to initial priors."""
        with self._connect() as conn:
            conn.execute("DELETE FROM source_reliability")
            conn.execute("DELETE FROM calibration_samples")
            conn.commit()
        self._ensure_defaults()

    def get_all_sources(self) -> list[SourceState]:
        """Return current Beta state and drift status for all signals."""
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM source_reliability ORDER BY signal ASC"
            ).fetchall()

        states: list[SourceState] = []
        for row in rows:
            alpha = float(row["alpha"])
            beta = float(row["beta"])
            recent = [int(x) for x in json.loads(row["recent_agreements_json"])]
            rolling = round(sum(recent) / len(recent), 4) if recent else None
            drift = bool(row["drift_alert"])
            mean_rel = alpha / (alpha + beta)
            effective_rel = round(max(0.15, mean_rel * (0.65 if drift else 1.0)), 4)
            states.append(
                SourceState(
                    signal=str(row["signal"]),
                    alpha=round(alpha, 4),
                    beta=round(beta, 4),
                    reliability=effective_rel,
                    total_outcomes=int(row["total_outcomes"]),
                    recent_agreements=recent,
                    rolling_agreement=rolling,
                    drift_alert=drift,
                    blame_count=int(row["blame_count"]),
                )
            )
        return states

    def get_reliability_map(self) -> dict[str, float]:
        """Return effective reliability score per signal for Decision Core."""
        return {s.signal: s.reliability for s in self.get_all_sources()}

    def update_from_outcome(
        self,
        trace: AuditTraceRecord,
        outcome: OutcomeRecord,
        attribution: Optional[AttributionRecord],
    ) -> list[SourceState]:
        """Update Beta posteriors, drift flags, and calibration history from one outcome."""
        actual_y = 1 if outcome.status == "BAD" else 0
        raw_log_odds = PRIOR_LOG_ODDS + sum(item.contribution for item in trace.evidence)

        blamed_signals = {
            s.target
            for s in (attribution.suspects[:2] if attribution else [])
            if s.cause == "SOURCE_UNRELIABLE" and s.target is not None
        }

        with self._connect() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO calibration_samples (trace_id, raw_log_odds, outcome_y)
                VALUES (?, ?, ?)
                """,
                (trace.trace_id, float(raw_log_odds), int(actual_y)),
            )

            for item in trace.evidence:
                row = conn.execute(
                    "SELECT * FROM source_reliability WHERE signal = ?",
                    (item.signal,),
                ).fetchone()
                if row is None:
                    alpha, beta, total, recent, blame = 7.5, 2.5, 0, [], 0
                else:
                    alpha = float(row["alpha"])
                    beta = float(row["beta"])
                    total = int(row["total_outcomes"])
                    recent = [int(x) for x in json.loads(row["recent_agreements_json"])]
                    blame = int(row["blame_count"])

                # Determine whether this source agreed with the realized outcome.
                if item.direction == "neutral":
                    agreed = 1 if actual_y == 0 else 0
                elif actual_y == 1:
                    agreed = 1 if item.direction == "risky" else 0
                else:
                    agreed = 1 if item.direction == "safe" else 0

                step_weight = min(1.5, 0.4 + abs(item.contribution))
                if agreed == 1:
                    alpha += step_weight
                else:
                    penalty = step_weight * (1.8 if item.signal in blamed_signals else 1.0)
                    beta += penalty

                if item.signal in blamed_signals:
                    blame += 1

                recent.append(agreed)
                recent = recent[-DRIFT_WINDOW:]
                rolling = sum(recent) / len(recent)
                drift = 1 if (len(recent) >= 4 and rolling < DRIFT_AGREEMENT_THRESHOLD) else 0

                conn.execute(
                    """
                    INSERT OR REPLACE INTO source_reliability (
                        signal, alpha, beta, total_outcomes, recent_agreements_json, drift_alert, blame_count
                    ) VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        item.signal,
                        round(alpha, 4),
                        round(beta, 4),
                        total + 1,
                        json.dumps(recent),
                        drift,
                        blame,
                    ),
                )
            conn.commit()

        return self.get_all_sources()

    def get_calibrator_fn(self) -> Optional[Callable[[float], float]]:
        """Fit a Platt logistic calibrator once >= 8 mixed-class outcomes exist."""
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT raw_log_odds, outcome_y FROM calibration_samples"
            ).fetchall()

        if len(rows) < 8:
            return None

        ys = np.array([int(r["outcome_y"]) for r in rows], dtype=int)
        if len(set(ys.tolist())) < 2:
            return None

        xs = np.array([[float(r["raw_log_odds"])] for r in rows], dtype=float)
        clf = LogisticRegression(random_state=0, C=1.0)
        clf.fit(xs, ys)

        def calibrated_prob(log_odds: float) -> float:
            # Blend 70% fitted Platt probability with 30% base sigmoid for small-sample stability
            platt_p = float(clf.predict_proba(np.array([[log_odds]]))[0, 1])
            return 0.7 * platt_p + 0.3 * sigmoid(log_odds)

        return calibrated_prob
