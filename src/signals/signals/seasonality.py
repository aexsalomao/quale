# Same-month seasonality (Heston & Sadka 2008). See signals_spec.md §4.12.

from __future__ import annotations

from datetime import date

import numpy as np
import polars as pl

from signals.core import Panel, SignalSpec

K_YEARS = 10
MIN_SAME_MONTH_OBS = 5

SPEC = SignalSpec(
    name="SEAS",
    native_frequency="M",
    lookback_days=K_YEARS * 252,
    skip_days=0,
    sign=1,
    min_obs=MIN_SAME_MONTH_OBS,
    inputs=frozenset({"P_adj"}),
    reference="heston_sadka_2008",
)


def compute(panel: Panel, asof: date, cal: str | None = None) -> pl.Series:
    """Mean return in calendar month m_t over the prior K years. See §4.12."""
    start = date(asof.year - K_YEARS, 1, 1)
    end_prev_year = date(asof.year - 1, 12, 31)

    simple = panel.simple_returns(start=start, end=end_prev_year)
    ticker_cols = [c for c in simple.columns if c != "date"]

    # Collapse daily returns to monthly compounded returns, keep only same-month.
    with_month = simple.with_columns(
        [
            pl.col("date").dt.year().alias("year"),
            pl.col("date").dt.month().alias("month"),
        ]
    )
    monthly = with_month.group_by(["year", "month"]).agg(
        [((1 + pl.col(c)).product() - 1).alias(c) for c in ticker_cols]
    )
    same_month = monthly.filter(pl.col("month") == asof.month)

    out: list[float | None] = []
    for c in ticker_cols:
        vals = same_month.get_column(c).drop_nulls().to_numpy()
        if vals.size < MIN_SAME_MONTH_OBS:
            out.append(None)
            continue
        out.append(float(np.mean(vals)))
    return pl.Series(name=SPEC.name, values=out)
