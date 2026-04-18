# Composite equity issuance (Daniel & Titman 2006). See signals_spec.md §4.10.

from __future__ import annotations

from datetime import date

import numpy as np
import polars as pl

from signals.core import Panel, SignalSpec
from signals.windows import skip_before

SPEC = SignalSpec(
    name="CEI",
    native_frequency="M",
    lookback_days=1260,
    skip_days=0,
    sign=-1,
    min_obs=1000,
    inputs=frozenset({"MCap", "P_adj"}),
    reference="daniel_titman_2006",
)


def compute(panel: Panel, asof: date, cal: str | None = None) -> pl.Series:
    """log(MCap_t / MCap_{t-1260}) − cumulative log total return over 5y. See §4.10."""
    start = skip_before(asof, SPEC.lookback_days, cal=cal)

    log_ret = panel.log_returns(start=start, end=asof)
    mcap_now = panel.mcap(asof).to_numpy()
    mcap_then_panel = panel.mcap_panel(start=start, end=start)
    ticker_cols = [c for c in mcap_then_panel.columns if c != "date"]
    mcap_then = mcap_then_panel.select(ticker_cols).to_numpy()[0]

    ret_mat = log_ret.select(ticker_cols).to_numpy()
    counts = np.sum(~np.isnan(ret_mat), axis=0)
    cum_ret = np.nansum(ret_mat, axis=0)

    valid = (
        (counts >= SPEC.min_obs)
        & (mcap_now > 0)
        & (mcap_then > 0)
    )
    out = np.where(valid, np.log(mcap_now / mcap_then) - cum_ret, np.nan)
    return pl.Series(name=SPEC.name, values=out)
