"""Conflict Detector (PRD Section 7.3).

Identifies opposing evidence items with sufficient reliability and widens
decision uncertainty instead of silently averaging disagreements away.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Sequence

from backend.trace.schema import ConflictItem, EvidenceItem

MIN_CONFLICT_RELIABILITY = 0.50
MIN_CONFLICT_MAGNITUDE = 0.12


@dataclass(frozen=True)
class ConflictAnalysis:
    """Detected evidence conflicts and resulting uncertainty penalty."""

    conflicts: list[ConflictItem]
    uncertainty_penalty: float


def detect_conflicts(evidence: Sequence[EvidenceItem]) -> ConflictAnalysis:
    """Detect opposing safe vs risky evidence pairs and compute uncertainty widening."""
    safe_items = [
        item
        for item in evidence
        if item.direction == "safe"
        and item.reliability >= MIN_CONFLICT_RELIABILITY
        and abs(item.contribution) >= MIN_CONFLICT_MAGNITUDE
    ]
    risky_items = [
        item
        for item in evidence
        if item.direction == "risky"
        and item.reliability >= MIN_CONFLICT_RELIABILITY
        and abs(item.contribution) >= MIN_CONFLICT_MAGNITUDE
    ]

    conflicts: list[ConflictItem] = []
    total_penalty = 0.0

    # Pair strongest opposing items cleanly without flooding the trace.
    safe_sorted = sorted(safe_items, key=lambda x: abs(x.contribution), reverse=True)
    risky_sorted = sorted(risky_items, key=lambda x: abs(x.contribution), reverse=True)

    seen_pairs: set[tuple[str, str]] = set()
    for s_item in safe_sorted:
        for r_item in risky_sorted:
            pair = tuple(sorted((s_item.id, r_item.id)))
            if pair in seen_pairs:
                continue
            seen_pairs.add(pair)

            geo_rel = math.sqrt(s_item.reliability * r_item.reliability)
            strength = min(1.0, (abs(s_item.contribution) + abs(r_item.contribution)) / 2.0)
            delta_unc = round(min(0.10, 0.03 + 0.07 * geo_rel * strength), 4)
            total_penalty += delta_unc

            conflicts.append(
                ConflictItem(
                    items=[s_item.id, r_item.id],
                    description=(
                        f"{s_item.signal} ({s_item.direction}, contrib {s_item.contribution:+.2f}) "
                        f"contradicts {r_item.signal} ({r_item.direction}, contrib {r_item.contribution:+.2f})"
                    ),
                    effect_on_uncertainty=f"+{delta_unc:.2f}",
                )
            )
            if len(conflicts) >= 4:
                break
        if len(conflicts) >= 4:
            break

    return ConflictAnalysis(
        conflicts=conflicts,
        uncertainty_penalty=round(min(0.24, total_penalty), 4),
    )
