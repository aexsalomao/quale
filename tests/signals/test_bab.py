from __future__ import annotations

from signals.signals import bab


def test_spec_matches_signals_spec_md() -> None:
    assert bab.SPEC.name == "BAB"
    # BAB is sign-adjusted at the signal level (already negated beta)
    assert bab.SPEC.sign == 1
    assert bab.SPEC.lookback_days == 1250
    assert bab.SPEC.min_obs == 750
    assert bab.SPEC.inputs == frozenset({"P_adj", "r_m", "r_f"})
