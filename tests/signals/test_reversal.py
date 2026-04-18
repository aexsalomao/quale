from __future__ import annotations

from signals.signals import reversal


def test_spec_matches_signals_spec_md() -> None:
    assert reversal.SPEC.name == "STR"
    assert reversal.SPEC.sign == -1
    assert reversal.SPEC.lookback_days == 21
    assert reversal.SPEC.skip_days == 1
    assert reversal.SPEC.min_obs == 18
    assert reversal.SPEC.inputs == frozenset({"P_adj"})
