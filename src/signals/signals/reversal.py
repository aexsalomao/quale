# Short-term reversal (Jegadeesh 1990). See signals_spec.md §4.2.
# File named reversal.py to avoid shadowing the `str` builtin.

from __future__ import annotations

from datetime import date

import polars as pl

from signals.core import Panel, SignalSpec
from signals.windows import skip_before

SPEC = SignalSpec(
    name="STR",
    native_frequency="M",
    lookback_days=21,
    skip_days=1,
    sign=-1,
    min_obs=18,
    inputs=frozenset({"P_adj"}),
    reference="jegadeesh_1990",
)


def compute(panel: Panel, asof: date, cal: str | None = None) -> pl.Series:
    """Product of 1+r over [t-21, t-1]. See §4.2. Sign applied by consumer."""
    start = skip_before(asof, SPEC.lookback_days, cal=cal)
    end = skip_before(asof, SPEC.skip_days, cal=cal)

    simple = panel.simple_returns(start=start, end=end)
    ticker_cols = [c for c in simple.columns if c != "date"]
    agg = simple.select(
        [
            pl.when(pl.col(c).count() >= SPEC.min_obs)
            .then((1 + pl.col(c)).product() - 1)
            .otherwise(None)
            .alias(c)
            for c in ticker_cols
        ]
    )
    return pl.Series(name=SPEC.name, values=agg.row(0))
