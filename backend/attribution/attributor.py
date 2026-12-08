"""Evidence-level Error Attributor (PRD Section 7.9)."""

from __future__ import annotations

from typing import Optional

from backend.trace.schema import (
    AttributionCause,
    AttributionRecord,
    AuditTraceRecord,
    OutcomeRecord,
    SuspectItem,
)


def decision_agrees_with_outcome(label: str, status: str) -> bool:
    """Return True if the release verdict aligns with the observed outcome."""
    if status == "GOOD":
        return label in ("SHIP", "SHIP_WITH_CANARY")
    if status == "BAD":
        return label == "HOLD"
    return False


def attribute_error(
    trace: AuditTraceRecord,
    outcome: OutcomeRecord,
) -> Optional[AttributionRecord]:
    """Rank suspect causes when decision and post-release outcome disagree."""
    if decision_agrees_with_outcome(trace.decision.label, outcome.status):
        return None

    suspects: list[SuspectItem] = []
    actual_is_bad = outcome.status == "BAD"

    # 1. SOURCE_UNRELIABLE: sources whose strong contribution pointed the wrong way
    for item in trace.evidence:
        pointed_wrong = (
            (actual_is_bad and item.direction == "safe")
            or ((not actual_is_bad) and item.direction == "risky")
        )
        if pointed_wrong:
            score = round(
                min(0.95, 0.25 + abs(item.contribution) * 0.55 + item.reliability * 0.20),
                4,
            )
            suspects.append(
                SuspectItem(
                    cause="SOURCE_UNRELIABLE",
                    target=item.signal,
                    score=score,
                    reason=(
                        f"{item.signal} ({item.id}) pointed {item.direction} "
                        f"(contrib={item.contribution:+.3f}, rel={item.reliability:.2f}) "
                        f"while outcome was {outcome.status}."
                    ),
                )
            )

    # 2. MISSING_EVIDENCE: absent signal ranked by VoI
    if trace.missing_evidence:
        top_missing = trace.missing_evidence[0]
        score = round(
            min(0.92, 0.35 + top_missing.expected_uncertainty_reduction * 2.2),
            4,
        )
        suspects.append(
            SuspectItem(
                cause="MISSING_EVIDENCE",
                target=top_missing.signal,
                score=score,
                reason=(
                    f"Absent signal '{top_missing.signal}' (VoI rank #{top_missing.voi_rank}) "
                    f"left uncertainty unaddressed."
                ),
            )
        )

    # 3. POLICY_GAP: BAD outcome when all evaluated policies passed
    if actual_is_bad and all(p.result == "pass" for p in trace.policies):
        suspects.append(
            SuspectItem(
                cause="POLICY_GAP",
                target="policies",
                score=0.42,
                reason="All configured policies passed prior to a BAD release outcome.",
            )
        )

    # 4. MISCALIBRATION: large probability error
    target_y = 1.0 if actual_is_bad else 0.0
    prob_err = abs(trace.decision.p_fail - target_y)
    if prob_err >= 0.45:
        suspects.append(
            SuspectItem(
                cause="MISCALIBRATION",
                target="decision_core",
                score=round(min(0.88, prob_err * 0.85), 4),
                reason=(
                    f"Predicted p_fail={trace.decision.p_fail:.2f} diverged sharply "
                    f"from observed {outcome.status}."
                ),
            )
        )

    # 5. UNFORESEEABLE floor
    suspects.append(
        SuspectItem(
            cause="UNFORESEEABLE",
            target=None,
            score=0.20,
            reason="Residual variance not captured by pre-release telemetry.",
        )
    )

    suspects.sort(key=lambda s: (-s.score, s.cause))
    primary_cause: AttributionCause = suspects[0].cause

    return AttributionRecord(
        primary_cause=primary_cause,
        suspects=suspects[:5],
        recorded_at=outcome.recorded_at,
    )
