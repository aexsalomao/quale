from __future__ import annotations

from signals.signals import overnight


def test_spec_matches_signals_spec_md() -> None:
    assert overnight.SPEC.name == "ON"
    assert overnight.SPEC.sign == 1
    assert overnight.SPEC.lookback_days == 21
    assert overnight.SPEC.min_obs == 15
    assert overnight.SPEC.inputs == frozenset({"OHLC_raw", "CA"})
