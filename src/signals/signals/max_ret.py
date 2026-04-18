# MAX lottery signal (Bali, Cakici & Whitelaw 2011). See signals_spec.md §4.6.
# File named max_ret.py to avoid shadowing the `max` builtin.

from __future__ import annotations

from datetime import date

import numpy as np
import polars as pl

from signals.core import Panel, SignalSpec
from signals.windows import skip_before

N_LARGEST = 5  # primary spec (Bali et al. 2017); N=1 is reported as robustness

SPEC = SignalSpec(
    name="MAX",
    native_frequency="M",
    lookback_days=21,
    skip_days=0,
    sign=-1,
    min_obs=15,
    inputs=frozenset({"P_adj"}),
    reference="bali_cakici_whitelaw_2011",
)


def compute(panel: Panel, asof: date, cal: str | None = None) -> pl.Series:
    """Mean of top-N daily returns in the prior 21 days. See §4.6."""
    start = skip_before(asof, SPEC.lookback_days - 1, cal=cal)
    returns = panel.simple_returns(start=start, end=asof)

    ticker_cols = [c for c in returns.columns if c != "date"]
    mat = returns.select(ticker_cols).to_numpy()

    out: list[float | None] = []
    for j in range(mat.shape[1]):
        col = mat[:, j]
        col = col[~np.isnan(col)]
        if col.size < SPEC.min_obs:
            out.append(None)
            continue
        # Deterministic: stable partition, then take the top N.
        n = min(N_LARGEST, col.size)
        top = np.sort(col, kind="stable")[-n:]
        out.append(float(top.mean()))

    return pl.Series(name=SPEC.name, values=out)
