from __future__ import annotations

from signals.signals import max_ret


def test_spec_matches_signals_spec_md() -> None:
    assert max_ret.SPEC.name == "MAX"
    assert max_ret.SPEC.sign == -1
    assert max_ret.SPEC.lookback_days == 21
    assert max_ret.SPEC.min_obs == 15
    assert max_ret.SPEC.inputs == frozenset({"P_adj"})
