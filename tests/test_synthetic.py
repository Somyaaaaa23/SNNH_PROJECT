"""Tests for the seeded synthetic release generator."""

from __future__ import annotations

import pytest

from backend.outcomes.synthetic import (
    SYNTHETIC_SIGNALS,
    generate_synthetic_release,
    generate_synthetic_replay,
)


def test_synthetic_generator_is_deterministic_for_same_seed() -> None:
    a = generate_synthetic_release(seed=42, release_index=3)
    b = generate_synthetic_release(seed=42, release_index=3)
    assert a.model_dump(mode="json") == b.model_dump(mode="json")


def test_synthetic_generator_produces_at_least_five_labelled_signals() -> None:
    candidate = generate_synthetic_release(seed=7, release_index=0)
    assert candidate.synthetic is True
    assert len(candidate.evidence) >= 5
    signals = {item.signal for item in candidate.evidence}
    assert signals == set(SYNTHETIC_SIGNALS)
    for item in candidate.evidence:
        assert item.provenance.synthetic is True
        assert item.provenance.source.startswith("synthetic:")


def test_synthetic_replay_injects_degraded_source_mid_replay() -> None:
    replay = generate_synthetic_replay(
        seed=99, count=8, degrade_source="test_results", degrade_after=5
    )
    assert len(replay) == 8

    for idx, cand in enumerate(replay):
        test_ev = next(e for e in cand.evidence if e.signal == "test_results")
        if idx < 5:
            assert cand.degraded_source is None
            assert test_ev.provenance.degraded is False
        else:
            assert cand.degraded_source == "test_results"
            assert test_ev.provenance.degraded is True
            assert test_ev.direction == "safe"
            assert test_ev.value["synthetic_note"] == "injected_degraded_source"


def test_invalid_degrade_source_raises() -> None:
    with pytest.raises(ValueError):
        generate_synthetic_release(seed=1, degrade_source="unknown_signal")
