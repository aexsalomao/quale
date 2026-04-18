# 52-week high (George & Hwang 2004). See signals_spec.md §4.3.

from __future__ import annotations

from datetime import date

import polars as pl

from signals.core import Panel, SignalSpec
from signals.windows import skip_before

SPEC = SignalSpec(
    name="FH",
    native_frequency="M",
    lookback_days=252,
    skip_days=0,
    sign=1,
    min_obs=200,
    inputs=frozenset({"P_adj"}),
    reference="george_hwang_2004",
)


def compute(panel: Panel, asof: date, cal: str | None = None) -> pl.Series:
    """P_t / max(P over [t-251, t]). See §4.3."""
    start = skip_before(asof, SPEC.lookback_days - 1, cal=cal)

    adj_close = panel.adj("close")
    window = adj_close.filter(
        (pl.col("date") >= start) & (pl.col("date") <= asof)
    ).sort("date")

    ticker_cols = [c for c in window.columns if c != "date"]
    last_row = window.filter(pl.col("date") == window.get_column("date").max())
    agg = window.select(
        [
            pl.when(pl.col(c).count() >= SPEC.min_obs)
            .then(last_row.get_column(c)[0] / pl.col(c).max())
            .otherwise(None)
            .alias(c)
            for c in ticker_cols
        ]
    )
    return pl.Series(name=SPEC.name, values=agg.row(0))
