from __future__ import annotations

from signals.signals import mom_12_1


def test_spec_matches_signals_spec_md() -> None:
    assert mom_12_1.SPEC.name == "MOM_12_1"
    assert mom_12_1.SPEC.sign == 1
    assert mom_12_1.SPEC.lookback_days == 252
    assert mom_12_1.SPEC.skip_days == 21
    assert mom_12_1.SPEC.min_obs == 200
    assert mom_12_1.SPEC.inputs == frozenset({"P_adj"})


def test_deterministic(synthetic_panel, asof) -> None:  # type: ignore[no-untyped-def]
    r1 = mom_12_1.compute(synthetic_panel, asof=asof)
    r2 = mom_12_1.compute(synthetic_panel, asof=asof)
    assert r1.to_list() == r2.to_list()
