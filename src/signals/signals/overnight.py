# Overnight return (Lou, Polk & Skouras 2019). See signals_spec.md §4.11.

from __future__ import annotations

from datetime import date

import numpy as np
import polars as pl

from signals.core import Panel, SignalSpec
from signals.windows import skip_before

SPEC = SignalSpec(
    name="ON",
    native_frequency="M",
    lookback_days=21,
    skip_days=0,
    sign=1,
    min_obs=15,
    inputs=frozenset({"OHLC_raw", "CA"}),
    reference="lou_polk_skouras_2019",
)


def compute(panel: Panel, asof: date, cal: str | None = None) -> pl.Series:
    """Mean of close-to-open returns over prior 21 days, net of overnight CA. See §4.11."""
    start = skip_before(asof, SPEC.lookback_days, cal=cal)

    raw_open = panel.raw("open").filter(
        (pl.col("date") >= start) & (pl.col("date") <= asof)
    ).sort("date")
    raw_close = panel.raw("close").filter(
        (pl.col("date") >= start) & (pl.col("date") <= asof)
    ).sort("date")

    ca = panel.corp_actions().select("ticker", "ex_date", "factor")

    ticker_cols = [c for c in raw_open.columns if c != "date"]
    dates = raw_open.get_column("date").to_list()
    open_mat = raw_open.select(ticker_cols).to_numpy()
    close_mat = raw_close.select(ticker_cols).to_numpy()
    close_prev = np.vstack([np.full((1, close_mat.shape[1]), np.nan), close_mat[:-1]])

    # Build per-day, per-ticker adjustment factor from CA table.
    factor = np.zeros_like(open_mat)
    ca_rows = ca.iter_rows(named=True)
    ticker_to_idx = {t: i for i, t in enumerate(ticker_cols)}
    date_to_idx = {d: i for i, d in enumerate(dates)}
    for row in ca_rows:
        d_i = date_to_idx.get(row["ex_date"])
        t_i = ticker_to_idx.get(row["ticker"])
        if d_i is None or t_i is None:
            continue
        factor[d_i, t_i] = float(row["factor"] or 0.0)

    denom = close_prev * (1 + factor)
    overnight = np.where(denom > 0, open_mat / denom - 1, np.nan)

    out: list[float | None] = []
    for j in range(overnight.shape[1]):
        col = overnight[:, j]
        col = col[~np.isnan(col)]
        if col.size < SPEC.min_obs:
            out.append(None)
            continue
        out.append(float(col.mean()))
    return pl.Series(name=SPEC.name, values=out)
