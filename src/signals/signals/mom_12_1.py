# 12-1 momentum (Jegadeesh & Titman 1993). See signals_spec.md §4.1.

from __future__ import annotations

from datetime import date

import polars as pl

from signals.core import Panel, SignalSpec
from signals.windows import skip_before

SPEC = SignalSpec(
    name="MOM_12_1",
    native_frequency="M",
    lookback_days=252,
    skip_days=21,
    sign=1,
    min_obs=200,
    inputs=frozenset({"P_adj"}),
    reference="jegadeesh_titman_1993",
)


def compute(panel: Panel, asof: date, cal: str | None = None) -> pl.Series:
    """Cumulative log return from t-12m to t-1m, skip-1m. See §4.1."""
    d_12 = skip_before(asof, SPEC.lookback_days, cal=cal)
    d_1 = skip_before(asof, SPEC.skip_days, cal=cal)

    log_ret = panel.log_returns(start=d_12, end=d_1)
    ticker_cols = [c for c in log_ret.columns if c != "date"]
    agg = log_ret.select(
        [
            pl.when(pl.col(c).count() >= SPEC.min_obs)
            .then(pl.col(c).sum())
            .otherwise(None)
            .alias(c)
            for c in ticker_cols
        ]
    )
    return pl.Series(name=SPEC.name, values=agg.row(0))
