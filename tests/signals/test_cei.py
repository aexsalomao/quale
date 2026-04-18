from __future__ import annotations

from signals.signals import cei


def test_spec_matches_signals_spec_md() -> None:
    assert cei.SPEC.name == "CEI"
    assert cei.SPEC.sign == -1
    assert cei.SPEC.lookback_days == 1260
    assert cei.SPEC.min_obs == 1000
    assert cei.SPEC.inputs == frozenset({"MCap", "P_adj"})
