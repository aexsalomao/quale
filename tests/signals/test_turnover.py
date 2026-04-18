from __future__ import annotations

from signals.signals import turnover


def test_spec_matches_signals_spec_md() -> None:
    assert turnover.SPEC.name == "TURN"
    assert turnover.SPEC.sign == -1
    assert turnover.SPEC.lookback_days == 21
    assert turnover.SPEC.min_obs == 15
    assert turnover.SPEC.inputs == frozenset({"V", "S"})
