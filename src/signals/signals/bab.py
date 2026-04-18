# Betting Against Beta (Frazzini & Pedersen 2014). See signals_spec.md §4.5.

from __future__ import annotations

from datetime import date

import numpy as np
import polars as pl

from signals.core import Panel, SignalSpec
from signals.windows import skip_before

VOL_WINDOW = 252
CORR_WINDOW = 1250
SHRINK_TS = 0.6
SHRINK_PRIOR = 0.4
OVERLAP_K = 3

SPEC = SignalSpec(
    name="BAB",
    native_frequency="M",
    lookback_days=CORR_WINDOW,
    skip_days=0,
    sign=1,  # signal is already sign-adjusted (negative beta)
    min_obs=750,
    inputs=frozenset({"P_adj", "r_m", "r_f"}),
    reference="frazzini_pedersen_2014",
)


def _overlapping_log_excess(
    r: np.ndarray, r_f: np.ndarray, k: int
) -> np.ndarray:
    """Overlapping k-day log excess returns; Dimson 1979 style."""
    excess = np.log1p(r) - np.log1p(r_f)
    acc = np.full_like(excess, np.nan)
    for i in range(k - 1, excess.size):
        window = excess[i - k + 1 : i + 1]
        if np.any(np.isnan(window)):
            continue
        acc[i] = window.sum()
    return acc


def compute(panel: Panel, asof: date, cal: str | None = None) -> pl.Series:
    """Negative shrunken CAPM beta via correlation × volatility-ratio decomposition.
    See §4.5."""
    corr_start = skip_before(asof, CORR_WINDOW, cal=cal)
    vol_start = skip_before(asof, VOL_WINDOW, cal=cal)

    returns_corr = panel.simple_returns(start=corr_start, end=asof)
    r_m_corr = panel.market_return(start=corr_start, end=asof).to_numpy()
    r_f_corr = panel.risk_free(start=corr_start, end=asof).to_numpy()

    returns_vol = panel.simple_returns(start=vol_start, end=asof)
    r_m_vol = panel.market_return(start=vol_start, end=asof).to_numpy()
    r_f_vol = panel.risk_free(start=vol_start, end=asof).to_numpy()

    ticker_cols = [c for c in returns_corr.columns if c != "date"]
    ret_corr_mat = returns_corr.select(ticker_cols).to_numpy()
    ret_vol_mat = returns_vol.select(ticker_cols).to_numpy()

    m_log_excess_corr = _overlapping_log_excess(r_m_corr, r_f_corr, OVERLAP_K)
    m_log_excess_vol = np.log1p(r_m_vol) - np.log1p(r_f_vol)
    sigma_m = np.nanstd(m_log_excess_vol, ddof=1) * np.sqrt(252)

    out: list[float | None] = []
    for j, _ in enumerate(ticker_cols):
        r = ret_corr_mat[:, j]
        r_v = ret_vol_mat[:, j]

        i_log_excess_corr = _overlapping_log_excess(r, r_f_corr, OVERLAP_K)
        mask_c = ~np.isnan(i_log_excess_corr) & ~np.isnan(m_log_excess_corr)
        if mask_c.sum() < SPEC.min_obs:
            out.append(None)
            continue
        rho = float(
            np.corrcoef(i_log_excess_corr[mask_c], m_log_excess_corr[mask_c])[0, 1]
        )

        i_log_excess_vol = np.log1p(r_v) - np.log1p(r_f_vol)
        mask_v = ~np.isnan(i_log_excess_vol)
        if mask_v.sum() < 120:
            out.append(None)
            continue
        sigma_i = float(np.nanstd(i_log_excess_vol[mask_v], ddof=1)) * np.sqrt(252)

        beta_ts = rho * sigma_i / sigma_m if sigma_m > 0 else np.nan
        beta = SHRINK_TS * beta_ts + SHRINK_PRIOR * 1.0
        out.append(-float(beta))

    return pl.Series(name=SPEC.name, values=out)
