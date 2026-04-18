# Idiosyncratic volatility (Ang et al. 2006). See signals_spec.md §4.4.

from __future__ import annotations

from datetime import date

import numpy as np
import polars as pl

from signals.core import Panel, SignalSpec
from signals.windows import skip_before

SPEC = SignalSpec(
    name="IVOL",
    native_frequency="M",
    lookback_days=21,
    skip_days=0,
    sign=-1,
    min_obs=15,
    inputs=frozenset({"P_adj", "r_m", "r_f"}),
    reference="ang_hodrick_xing_zhang_2006",
)


def compute(panel: Panel, asof: date, cal: str | None = None) -> pl.Series:
    """OLS CAPM residual stdev over prior 21 days. See §4.4."""
    start = skip_before(asof, SPEC.lookback_days - 1, cal=cal)

    returns = panel.simple_returns(start=start, end=asof)
    r_m = panel.market_return(start=start, end=asof).to_numpy()
    r_f = panel.risk_free(start=start, end=asof).to_numpy()

    ticker_cols = [c for c in returns.columns if c != "date"]
    ret_mat = returns.select(ticker_cols).to_numpy()  # (T, N)
    excess_m = r_m - r_f  # (T,)

    out: list[float | None] = []
    x_design = np.column_stack([np.ones_like(excess_m), excess_m])

    for j, _ticker in enumerate(ticker_cols):
        y = ret_mat[:, j] - r_f
        mask = ~np.isnan(y) & ~np.isnan(excess_m)
        if mask.sum() < SPEC.min_obs:
            out.append(None)
            continue
        x = x_design[mask]
        y_m = y[mask]
        # Least-squares CAPM residuals; stable via numpy.lstsq (SVD).
        coef, *_ = np.linalg.lstsq(x, y_m, rcond=None)
        resid = y_m - x @ coef
        dof = resid.size - 2
        ivol = float(np.sqrt((resid @ resid) / dof)) if dof > 0 else None
        out.append(ivol)

    return pl.Series(name=SPEC.name, values=out)
