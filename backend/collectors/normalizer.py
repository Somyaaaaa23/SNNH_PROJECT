"""Evidence collector normalization helpers."""

from __future__ import annotations

from typing import Any, Mapping, Optional

from backend.trace.schema import EvidenceDirection, EvidenceItem, EvidenceProvenance

SUPPORTED_SIGNALS: tuple[str, ...] = (
    "test_results",
    "coverage",
    "static_analysis",
    "diff_risk",
    "dependency_risk",
    "review_signals",
)


def normalize_signal(
    item_id: str,
    signal: str,
    value: Mapping[str, Any],
    source: str,
    fetched_at: str,
    reliability: float = 0.75,
    direction: Optional[EvidenceDirection] = None,
    run_id: Optional[str] = None,
    version: Optional[str] = None,
    fetch_method: Optional[str] = None,
    synthetic: bool = False,
    degraded: bool = False,
) -> EvidenceItem:
    """Normalize a raw signal observation into a schema-valid EvidenceItem."""
    if not signal:
        raise ValueError("signal must be non-empty")

    inferred_dir: EvidenceDirection = direction or "neutral"
    if direction is None:
        if signal == "test_results":
            inferred_dir = (
                "risky"
                if int(value.get("newly_failing", 0)) > 0
                or float(value.get("pass_rate", 1.0)) < 0.95
                else "safe"
            )
        elif signal == "dependency_risk":
            inferred_dir = (
                "risky" if int(value.get("known_vulns", 0)) > 0 else "safe"
            )
        elif signal == "static_analysis":
            inferred_dir = (
                "risky"
                if int(value.get("critical_findings", 0)) > 0
                or int(value.get("new_warnings", 0)) >= 3
                else "safe"
            )

    return EvidenceItem(
        id=item_id,
        signal=signal,
        value=dict(value),
        direction=inferred_dir,
        reliability=max(0.0, min(1.0, float(reliability))),
        contribution=0.0,
        provenance=EvidenceProvenance(
            source=source,
            fetched_at=fetched_at,
            run_id=run_id,
            version=version,
            fetch_method=fetch_method,
            synthetic=synthetic,
            degraded=degraded,
        ),
    )
