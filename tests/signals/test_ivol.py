from __future__ import annotations

from signals.signals import ivol


def test_spec_matches_signals_spec_md() -> None:
    assert ivol.SPEC.name == "IVOL"
    assert ivol.SPEC.sign == -1
    assert ivol.SPEC.lookback_days == 21
    assert ivol.SPEC.min_obs == 15
    assert ivol.SPEC.inputs == frozenset({"P_adj", "r_m", "r_f"})
