from __future__ import annotations

from signals.signals import seasonality


def test_spec_matches_signals_spec_md() -> None:
    assert seasonality.SPEC.name == "SEAS"
    assert seasonality.SPEC.sign == 1
    assert seasonality.SPEC.min_obs == 5
    assert seasonality.SPEC.inputs == frozenset({"P_adj"})


def test_registry_includes_all_twelve() -> None:
    from signals import REGISTRY

    expected = {
        "MOM_12_1", "STR", "FH", "IVOL", "BAB", "MAX",
        "ILLIQ", "TURN", "SIZE", "CEI", "ON", "SEAS",
    }
    assert set(REGISTRY.keys()) == expected
