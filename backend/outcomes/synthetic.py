"""Seeded synthetic release evidence generator (explicitly labelled synthetic).

Generates deterministic multi-signal release candidates for Phase 1 testing
and demo replay, with an option to inject a degraded source mid-replay.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any, Optional

import numpy as np
from pydantic import BaseModel, Field

from backend.trace.schema import EvidenceDirection, EvidenceItem, EvidenceProvenance

SYNTHETIC_SIGNALS: tuple[str, ...] = (
    "test_results",
    "coverage",
    "static_analysis",
    "diff_risk",
    "dependency_risk",
    "review_signals",
)

BASE_RELIABILITY: dict[str, float] = {
    "test_results": 0.84,
    "coverage": 0.76,
    "static_analysis": 0.80,
    "diff_risk": 0.78,
    "dependency_risk": 0.86,
    "review_signals": 0.72,
}

_BASE_TIME = datetime(2026, 12, 5, 10, 0, 0, tzinfo=timezone.utc)


class SyntheticReleaseCandidate(BaseModel):
    """A single synthetic release candidate with provenance-tagged evidence."""

    release_id: str
    timestamp: str
    seed: int
    release_index: int
    synthetic: bool = True
    degraded_source: Optional[str] = None
    expected_risk_profile: str
    evidence: list[EvidenceItem] = Field(default_factory=list)


def _iso(dt: datetime) -> str:
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def _build_signal_observation(
    rng: np.random.Generator,
    signal: str,
    risk_bias: float,
    degraded: bool,
) -> tuple[dict[str, Any], EvidenceDirection]:
    """Generate a signal observation dict and initial direction."""
    if signal == "test_results":
        if degraded:
            # Degraded test suite silently reports passing runs even under elevated risk.
            return (
                {
                    "pass_rate": 0.99,
                    "newly_failing": 0,
                    "flaky_rate": round(float(rng.uniform(0.18, 0.35)), 3),
                    "synthetic_note": "injected_degraded_source",
                },
                "safe",
            )
        if risk_bias > 0.55:
            newly_failing = int(rng.integers(1, 5))
            pass_rate = round(float(rng.uniform(0.80, 0.94)), 3)
            return (
                {
                    "pass_rate": pass_rate,
                    "newly_failing": newly_failing,
                    "flaky_rate": round(float(rng.uniform(0.01, 0.08)), 3),
                },
                "risky",
            )
        return (
            {
                "pass_rate": round(float(rng.uniform(0.97, 1.0)), 3),
                "newly_failing": 0,
                "flaky_rate": round(float(rng.uniform(0.0, 0.03)), 3),
            },
            "safe",
        )

    if signal == "coverage":
        if degraded:
            return (
                {
                    "line_delta": 0.04,
                    "touched_module_coverage": 0.92,
                    "synthetic_note": "injected_degraded_source",
                },
                "safe",
            )
        if risk_bias > 0.55:
            delta = round(float(rng.uniform(-0.08, -0.01)), 3)
            mod_cov = round(float(rng.uniform(0.32, 0.62)), 3)
            return (
                {"line_delta": delta, "touched_module_coverage": mod_cov},
                "risky",
            )
        delta = round(float(rng.uniform(0.0, 0.05)), 3)
        mod_cov = round(float(rng.uniform(0.75, 0.96)), 3)
        return (
            {"line_delta": delta, "touched_module_coverage": mod_cov},
            "safe",
        )

    if signal == "static_analysis":
        if degraded:
            return (
                {
                    "new_warnings": 0,
                    "critical_findings": 0,
                    "synthetic_note": "injected_degraded_source",
                },
                "safe",
            )
        if risk_bias > 0.65:
            warnings = int(rng.integers(3, 12))
            critical = int(rng.integers(0, 2))
            return (
                {"new_warnings": warnings, "critical_findings": critical},
                "risky",
            )
        warnings = int(rng.integers(0, 2))
        return (
            {"new_warnings": warnings, "critical_findings": 0},
            "safe" if warnings == 0 else "neutral",
        )

    if signal == "diff_risk":
        if degraded:
            return (
                {
                    "lines_changed": 12,
                    "files_touched": 1,
                    "fragile_module_churn": 0.05,
                    "has_migration": False,
                    "synthetic_note": "injected_degraded_source",
                },
                "safe",
            )
        if risk_bias > 0.5:
            return (
                {
                    "lines_changed": int(rng.integers(260, 920)),
                    "files_touched": int(rng.integers(8, 30)),
                    "fragile_module_churn": round(float(rng.uniform(0.55, 0.95)), 3),
                    "has_migration": bool(rng.random() < 0.45),
                },
                "risky",
            )
        return (
            {
                "lines_changed": int(rng.integers(15, 140)),
                "files_touched": int(rng.integers(1, 6)),
                "fragile_module_churn": round(float(rng.uniform(0.02, 0.25)), 3),
                "has_migration": False,
            },
            "safe",
        )

    if signal == "dependency_risk":
        if degraded:
            return (
                {
                    "changed_deps": 0,
                    "known_vulns": 0,
                    "synthetic_note": "injected_degraded_source",
                },
                "safe",
            )
        if risk_bias > 0.72:
            return (
                {
                    "changed_deps": int(rng.integers(1, 5)),
                    "known_vulns": int(rng.integers(1, 3)),
                },
                "risky",
            )
        changed = int(rng.integers(0, 2))
        return (
            {"changed_deps": changed, "known_vulns": 0},
            "safe" if changed == 0 else "neutral",
        )

    if signal == "review_signals":
        if degraded:
            return (
                {
                    "approvals": 3,
                    "review_minutes": 90,
                    "unresolved_comments": 0,
                    "synthetic_note": "injected_degraded_source",
                },
                "safe",
            )
        if risk_bias > 0.55:
            return (
                {
                    "approvals": int(rng.integers(0, 2)),
                    "review_minutes": int(rng.integers(2, 15)),
                    "unresolved_comments": int(rng.integers(1, 5)),
                },
                "risky",
            )
        return (
            {
                "approvals": int(rng.integers(2, 4)),
                "review_minutes": int(rng.integers(25, 140)),
                "unresolved_comments": 0,
            },
            "safe",
        )

    raise ValueError(f"Unsupported synthetic signal: {signal}")


def generate_synthetic_release(
    seed: int,
    release_index: int = 0,
    degrade_source: Optional[str] = None,
    degrade_after: int = 5,
    omit_signals: Optional[list[str]] = None,
) -> SyntheticReleaseCandidate:
    """Deterministically generate one synthetic release candidate with >=5 signals."""
    if degrade_source is not None and degrade_source not in SYNTHETIC_SIGNALS:
        raise ValueError(f"Unknown degrade_source: {degrade_source}")

    omitted = set(omit_signals or [])
    release_seed = (seed * 1_000_003 + release_index * 7_919) & 0xFFFFFFFF
    rng = np.random.default_rng(release_seed)

    # Mix low, moderate, and high-risk synthetic releases deterministically.
    latent_risk = float(rng.uniform(0.10, 0.90))
    if latent_risk < 0.35:
        profile = "synthetic_low_risk"
    elif latent_risk < 0.65:
        profile = "synthetic_moderate_risk"
    else:
        profile = "synthetic_high_risk"

    ts = _BASE_TIME + timedelta(minutes=15 * release_index)
    pr_number = 1000 + release_index + int(rng.integers(1, 90))
    sha_int = int(rng.integers(0x1000000, 0xFFFFFFF))
    release_id = f"synthetic/panchnama-demo#PR-{pr_number}@{sha_int:07x}"

    active_degraded = (
        degrade_source
        if (degrade_source is not None and release_index >= degrade_after)
        else None
    )

    evidence: list[EvidenceItem] = []
    for idx, signal in enumerate(SYNTHETIC_SIGNALS, start=1):
        if signal in omitted:
            continue
        is_degraded = signal == active_degraded
        # Add per-signal jitter around latent risk so signals can naturally disagree.
        signal_risk = float(np.clip(latent_risk + rng.normal(0.0, 0.18), 0.0, 1.0))
        value, direction = _build_signal_observation(
            rng=rng,
            signal=signal,
            risk_bias=signal_risk,
            degraded=is_degraded,
        )
        fetched_at = _iso(ts - timedelta(minutes=max(1, 7 - idx)))
        evidence.append(
            EvidenceItem(
                id=f"ev_{idx:02d}",
                signal=signal,
                value=value,
                direction=direction,
                reliability=BASE_RELIABILITY[signal],
                contribution=0.0,
                provenance=EvidenceProvenance(
                    source=f"synthetic:{signal}",
                    run_id=f"syn_run_{seed}_{release_index}_{idx}",
                    version="synthetic-v1",
                    fetch_method="synthetic_generator",
                    fetched_at=fetched_at,
                    synthetic=True,
                    degraded=is_degraded,
                ),
            )
        )

    return SyntheticReleaseCandidate(
        release_id=release_id,
        timestamp=_iso(ts),
        seed=seed,
        release_index=release_index,
        synthetic=True,
        degraded_source=active_degraded,
        expected_risk_profile=profile,
        evidence=evidence,
    )


def generate_synthetic_replay(
    seed: int,
    count: int = 10,
    degrade_source: Optional[str] = "test_results",
    degrade_after: int = 5,
) -> list[SyntheticReleaseCandidate]:
    """Generate an ordered replay sequence of synthetic releases."""
    if count < 1:
        raise ValueError("count must be >= 1")
    return [
        generate_synthetic_release(
            seed=seed,
            release_index=i,
            degrade_source=degrade_source,
            degrade_after=degrade_after,
        )
        for i in range(count)
    ]
