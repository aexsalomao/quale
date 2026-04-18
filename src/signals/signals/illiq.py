# Amihud illiquidity (Amihud 2002). See signals_spec.md §4.7.

from __future__ import annotations

from datetime import date

import numpy as np
import polars as pl

from signals.core import Panel, SignalSpec
from signals.windows import skip_before

SCALE = 1e6  # cosmetic; see §4.7

SPEC = SignalSpec(
    name="ILLIQ",
    native_frequency="M",
    lookback_days=21,
    skip_days=0,
    sign=1,
    min_obs=15,
    inputs=frozenset({"P_adj", "P_raw", "V"}),
    reference="amihud_2002",
)


def compute(panel: Panel, asof: date, cal: str | None = None) -> pl.Series:
    """Mean of |r| / dollar-volume over prior 21 days. See §4.7."""
    start = skip_before(asof, SPEC.lookback_days - 1, cal=cal)

    returns = panel.simple_returns(start=start, end=asof)
    raw_close = panel.raw("close").filter(
        (pl.col("date") >= start) & (pl.col("date") <= asof)
    ).sort("date")
    volume = panel.volume(start=start, end=asof)

    ticker_cols = [c for c in returns.columns if c != "date"]
    ret_mat = returns.select(ticker_cols).to_numpy()
    price_mat = raw_close.select(ticker_cols).to_numpy()
    vol_mat = volume.select(ticker_cols).to_numpy()
    dvol = price_mat * vol_mat

    # Drop days with zero volume (→ inf), then average |r|/dvol.
    illiq_mat = np.where(dvol > 0, np.abs(ret_mat) / dvol, np.nan)

    out: list[float | None] = []
    for j in range(illiq_mat.shape[1]):
        col = illiq_mat[:, j]
        col = col[~np.isnan(col)]
        if col.size < SPEC.min_obs:
            out.append(None)
            continue
        out.append(float(col.mean() * SCALE))
    return pl.Series(name=SPEC.name, values=out)
