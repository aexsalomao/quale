from __future__ import annotations

from signals.signals import size


def test_spec_matches_signals_spec_md() -> None:
    assert size.SPEC.name == "SIZE"
    assert size.SPEC.sign == -1
    assert size.SPEC.lookback_days == 1
    assert size.SPEC.inputs == frozenset({"MCap"})
