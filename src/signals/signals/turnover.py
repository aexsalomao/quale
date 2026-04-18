# Turnover (Datar, Naik & Radcliffe 1998). See signals_spec.md §4.8.

from __future__ import annotations

from datetime import date

import numpy as np
import polars as pl

from signals.core import Panel, SignalSpec
from signals.windows import skip_before

SPEC = SignalSpec(
    name="TURN",
    native_frequency="M",
    lookback_days=21,
    skip_days=0,
    sign=-1,
    min_obs=15,
    inputs=frozenset({"V", "S"}),
    reference="datar_naik_radcliffe_1998",
)


def compute(panel: Panel, asof: date, cal: str | None = None) -> pl.Series:
    """Average daily V / S over prior 21 days. See §4.8."""
    start = skip_before(asof, SPEC.lookback_days - 1, cal=cal)

    vol = panel.volume(start=start, end=asof)
    shares = panel.shares(start=start, end=asof)

    ticker_cols = [c for c in vol.columns if c != "date"]
    v_mat = vol.select(ticker_cols).to_numpy()
    s_mat = shares.select(ticker_cols).to_numpy()
    turn_mat = np.where(s_mat > 0, v_mat / s_mat, np.nan)

    out: list[float | None] = []
    for j in range(turn_mat.shape[1]):
        col = turn_mat[:, j]
        col = col[~np.isnan(col)]
        if col.size < SPEC.min_obs:
            out.append(None)
            continue
        out.append(float(col.mean()))
    return pl.Series(name=SPEC.name, values=out)
