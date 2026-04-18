from __future__ import annotations

from signals.signals import fifty_two_high


def test_spec_matches_signals_spec_md() -> None:
    assert fifty_two_high.SPEC.name == "FH"
    assert fifty_two_high.SPEC.sign == 1
    assert fifty_two_high.SPEC.lookback_days == 252
    assert fifty_two_high.SPEC.min_obs == 200
    assert fifty_two_high.SPEC.inputs == frozenset({"P_adj"})
