"""Gap Analyzer and Value of Information (VoI) ranking (PRD Section 7.6)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence

from backend.trace.schema import EvidenceItem, MissingEvidenceItem

SIGNAL_BASE_UNCERTAINTY: dict[str, float] = {
    "test_results": 0.18,
    "dependency_risk": 0.16,
    "diff_risk": 0.15,
    "static_analysis": 0.13,
    "coverage": 0.11,
    "review_signals": 0.10,
}


@dataclass(frozen=True)
class GapAnalysis:
    """Missing signals ranked by Value of Information and total gap penalty."""

    missing_evidence: list[MissingEvidenceItem]
    uncertainty_penalty: float
    max_voi_reduction: float


def analyze_gaps(
    evidence: Sequence[EvidenceItem],
    expected_signals: Sequence[str],
    preliminary_p_fail: float,
) -> GapAnalysis:
    """Rank absent signals by expected reduction in decision uncertainty."""
    present = {item.signal for item in evidence}
    missing = [sig for sig in expected_signals if sig not in present]

    if not missing:
        return GapAnalysis(
            missing_evidence=[],
            uncertainty_penalty=0.0,
            max_voi_reduction=0.0,
        )

    # Proximity to the 0.35 uncertainty region increases Value of Information.
    boundary_factor = max(0.45, 1.15 - abs(preliminary_p_fail - 0.35) * 1.4)

    scored: list[tuple[str, float]] = []
    for sig in missing:
        base = SIGNAL_BASE_UNCERTAINTY.get(sig, 0.10)
        reduction = round(min(0.30, base * boundary_factor), 4)
        scored.append((sig, reduction))

    scored.sort(key=lambda pair: (-pair[1], pair[0]))

    items = [
        MissingEvidenceItem(
            signal=sig,
            voi_rank=rank,
            expected_uncertainty_reduction=reduction,
        )
        for rank, (sig, reduction) in enumerate(scored, start=1)
    ]
    total_penalty = round(min(0.25, sum(r * 0.45 for _, r in scored)), 4)
    max_voi = scored[0][1] if scored else 0.0

    return GapAnalysis(
        missing_evidence=items,
        uncertainty_penalty=total_penalty,
        max_voi_reduction=max_voi,
    )
