# Sanity checks on SignalSpec construction.

from __future__ import annotations

import pytest

from signals.core import SignalSpec


def test_spec_rejects_unknown_input_tokens() -> None:
    with pytest.raises(ValueError, match="Unknown input tokens"):
        SignalSpec(
            name="X",
            native_frequency="M",
            lookback_days=1,
            skip_days=0,
            sign=1,
            min_obs=1,
            inputs=frozenset({"not_a_real_token"}),
            reference="x",
        )


def test_spec_rejects_negative_params() -> None:
    with pytest.raises(ValueError, match="non-negative"):
        SignalSpec(
            name="X",
            native_frequency="M",
            lookback_days=-1,
            skip_days=0,
            sign=1,
            min_obs=1,
            inputs=frozenset({"P_adj"}),
            reference="x",
        )
