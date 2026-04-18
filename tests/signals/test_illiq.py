from __future__ import annotations

from signals.signals import illiq


def test_spec_matches_signals_spec_md() -> None:
    assert illiq.SPEC.name == "ILLIQ"
    assert illiq.SPEC.sign == 1
    assert illiq.SPEC.lookback_days == 21
    assert illiq.SPEC.min_obs == 15
    assert illiq.SPEC.inputs == frozenset({"P_adj", "P_raw", "V"})
