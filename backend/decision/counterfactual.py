"""Counterfactual solver: finds the smallest change that flips a release verdict."""

from __future__ import annotations

import math
from typing import Callable, Optional, Sequence

from backend.trace.schema import (
    DecisionLabel,
    EvidenceItem,
    MissingEvidenceItem,
)


def find_smallest_counterfactual(
    current_label: DecisionLabel,
    scored_items: Sequence[EvidenceItem],
    missing_evidence: Sequence[MissingEvidenceItem],
    hard_failures: Sequence[str],
    prior_log_odds: float,
    soft_penalty: float,
    half_width: float,
    conflict_count: int,
    max_voi: float,
    prob_fn: Callable[[float], float],
    classify_fn: Callable[[float, float, bool, int, int, float, int], DecisionLabel],
) -> Optional[str]:
    """Return a plain-English statement of the smallest change that flips the decision."""
    if current_label == "NEED_MORE_EVIDENCE":
        if missing_evidence:
            top = missing_evidence[0]
            return (
                f"Decision would leave NEED_MORE_EVIDENCE if '{top.signal}' "
                f"(VoI rank #{top.voi_rank}, expected uncertainty reduction {top.expected_uncertainty_reduction:.2f}) were supplied."
            )
        return "Decision requires additional evidence signals before a release verdict can be issued."

    if current_label == "HOLD" and hard_failures:
        if len(hard_failures) == 1:
            pol = hard_failures[0]
            if pol == "migration_two_approvals":
                return "Decision would flip from HOLD if a second approval satisfied hard policy 'migration_two_approvals'."
            return f"Decision would flip from HOLD if hard policy '{pol}' were satisfied."
        joined = ", ".join(hard_failures)
        return f"Decision would flip from HOLD only if hard policies ({joined}) were resolved."

    total_contrib = sum(item.contribution for item in scored_items)
    best_cost = math.inf
    best_msg: Optional[str] = None
    n_items = len(scored_items)
    n_missing = len(missing_evidence)

    for item in scored_items:
        # Candidate 1: remove this single item
        new_lo_remove = prior_log_odds + (total_contrib - item.contribution) + soft_penalty
        p_remove = prob_fn(new_lo_remove)
        lbl_remove = classify_fn(
            p_remove,
            min(1.0, p_remove + half_width),
            False,
            max(0, n_items - 1),
            n_missing + 1,
            max_voi,
            max(0, conflict_count - 1),
        )
        if lbl_remove != current_label and lbl_remove != "NEED_MORE_EVIDENCE":
            cost = abs(item.contribution)
            if cost < best_cost:
                best_cost = cost
                best_msg = (
                    f"Decision would flip to {lbl_remove} if {item.id} ({item.signal}, "
                    f"contribution {item.contribution:+.3f}) were removed."
                )

        # Candidate 2: reverse this single item's direction
        flipped_contrib = -item.contribution
        new_lo_flip = prior_log_odds + (total_contrib - item.contribution + flipped_contrib) + soft_penalty
        p_flip = prob_fn(new_lo_flip)
        lbl_flip = classify_fn(
            p_flip,
            min(1.0, p_flip + half_width),
            False,
            n_items,
            n_missing,
            max_voi,
            conflict_count,
        )
        if lbl_flip != current_label:
            cost = abs(flipped_contrib - item.contribution)
            if cost < best_cost:
                best_cost = cost
                target_dir = "safe" if item.contribution > 0 else "risky"
                best_msg = (
                    f"Decision would flip to {lbl_flip} if {item.id} ({item.signal}) "
                    f"pointed {target_dir} instead of {item.direction}."
                )

    if best_msg is not None:
        return best_msg

    return f"No single-item evidence change flips {current_label}; multiple signals would need to shift."
