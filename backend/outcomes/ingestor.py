"""Outcome Ingestor and Synthetic Delayed-Outcome Replay Simulator (PRD Section 7.8)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any, Optional

import numpy as np

from backend.attribution.attributor import attribute_error
from backend.learning.updater import LearningStore
from backend.outcomes.synthetic import SyntheticReleaseCandidate
from backend.trace.schema import AuditTraceRecord, OutcomeRecord
from backend.trace.store import TraceStore


def simulate_synthetic_outcome(
    candidate: SyntheticReleaseCandidate,
    trace: AuditTraceRecord,
) -> OutcomeRecord:
    """Deterministically generate a delayed synthetic outcome from latent risk.

    When a source was injected as degraded, the outcome reflects true underlying
    latent failure risk rather than the degraded source's false green signal.
    """
    rng_seed = (candidate.seed * 31_337 + candidate.release_index * 997) & 0xFFFFFFFF
    rng = np.random.default_rng(rng_seed)

    base_prob = {
        "synthetic_low_risk": 0.08,
        "synthetic_moderate_risk": 0.34,
        "synthetic_high_risk": 0.76,
    }.get(candidate.expected_risk_profile, 0.30)

    # Degraded injection simulates silent bugs slipping past a masked signal.
    if candidate.degraded_source is not None and candidate.expected_risk_profile != "synthetic_low_risk":
        base_prob = max(base_prob, 0.72)

    is_bad = bool(rng.random() < base_prob)
    base_dt = datetime.fromisoformat(trace.timestamp.replace("Z", "+00:00"))
    delay_hours = int(rng.integers(2, 60))
    recorded_at = (base_dt + timedelta(hours=delay_hours)).astimezone(timezone.utc).strftime(
        "%Y-%m-%dT%H:%M:%SZ"
    )

    if is_bad:
        kind = str(rng.choice(["rollback", "hotfix", "incident"]))
        return OutcomeRecord(
            status="BAD",
            kind=kind,
            recorded_at=recorded_at,
            details=(
                f"Synthetic {kind} recorded {delay_hours}h post-release"
                + (
                    f" (while {candidate.degraded_source} was degraded)"
                    if candidate.degraded_source
                    else ""
                )
            ),
            synthetic=True,
        )

    return OutcomeRecord(
        status="GOOD",
        kind="clean",
        recorded_at=recorded_at,
        details=f"Synthetic clean soak window ({delay_hours}h)",
        synthetic=True,
    )


def apply_outcome_amendment(
    store: TraceStore,
    learning_store: LearningStore,
    trace_id: str,
    outcome: OutcomeRecord,
) -> dict[str, Any]:
    """Attach an outcome & error attribution amendment and update Beta reliabilities."""
    bundle = store.get_trace_bundle(trace_id)
    if bundle is None:
        raise ValueError(f"Unknown trace_id: {trace_id}")

    trace = AuditTraceRecord.model_validate(bundle["trace"])
    attribution = attribute_error(trace=trace, outcome=outcome)
    amendment = store.append_amendment(
        {
            "amendment_id": store.next_amendment_id(),
            "trace_id": trace_id,
            "timestamp": outcome.recorded_at,
            "outcome": outcome.model_dump(mode="json"),
            "attribution": attribution.model_dump(mode="json") if attribution else None,
        }
    )
    updated_sources = learning_store.update_from_outcome(
        trace=trace,
        outcome=outcome,
        attribution=attribution,
    )

    return {
        "amendment": amendment.model_dump(mode="json"),
        "outcome": outcome.model_dump(mode="json"),
        "attribution": attribution.model_dump(mode="json") if attribution else None,
        "sources": [s.model_dump(mode="json") for s in updated_sources],
    }
