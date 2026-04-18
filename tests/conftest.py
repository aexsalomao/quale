# Shared fixtures: synthetic panels and a fake corporate-actions table.

from __future__ import annotations

from datetime import date, timedelta

import numpy as np
import polars as pl
import pytest

from signals.data.panel import InMemoryPanel


def _business_days(start: date, n: int) -> list[date]:
    out: list[date] = []
    d = start
    while len(out) < n:
        if d.weekday() < 5:
            out.append(d)
        d += timedelta(days=1)
    return out


@pytest.fixture
def tickers() -> list[str]:
    return ["AAA", "BBB", "CCC", "DDD"]


@pytest.fixture
def trading_days() -> list[date]:
    return _business_days(date(2019, 1, 1), 1300)


@pytest.fixture
def synthetic_panel(tickers: list[str], trading_days: list[date]) -> InMemoryPanel:
    rng = np.random.default_rng(seed=42)
    n_d, n_t = len(trading_days), len(tickers)
    daily_r = rng.normal(0.0005, 0.02, size=(n_d, n_t))
    price = 100 * np.exp(np.cumsum(daily_r, axis=0))

    def _long(values: np.ndarray, col: str) -> pl.DataFrame:
        rows = [
            {"date": d, "ticker": t, col: float(values[i, j])}
            for i, d in enumerate(trading_days)
            for j, t in enumerate(tickers)
        ]
        return pl.DataFrame(rows)

    ohlc_adj = pl.DataFrame(
        [
            {
                "date": d,
                "ticker": t,
                "open": float(price[i, j]),
                "high": float(price[i, j] * 1.01),
                "low": float(price[i, j] * 0.99),
                "close": float(price[i, j]),
            }
            for i, d in enumerate(trading_days)
            for j, t in enumerate(tickers)
        ]
    )
    ohlc_raw = ohlc_adj  # no splits/dividends in synthetic data
    volumes = _long(rng.integers(1_000_000, 5_000_000, size=(n_d, n_t)).astype(float), "volume")
    shares = _long(np.full((n_d, n_t), 1e8), "shares")
    mcap = _long(price * 1e8, "mcap")
    r_m = pl.DataFrame(
        {"date": trading_days, "r_m": daily_r.mean(axis=1).tolist()}
    )
    r_f = pl.DataFrame({"date": trading_days, "r_f": [0.0] * n_d})
    ca = pl.DataFrame(
        [{"ticker": t, "ex_date": trading_days[0], "event_type": "listing", "factor": 0.0}
         for t in tickers]
    )
    universe_snapshots = {d: list(tickers) for d in trading_days}

    return InMemoryPanel(
        prices_adj=ohlc_adj,
        prices_raw=ohlc_raw,
        volumes=volumes,
        shares_outstanding=shares,
        market_cap=mcap,
        market_return_series=r_m,
        risk_free_series=r_f,
        corp_actions_table=ca,
        universe_snapshots=universe_snapshots,
    )


@pytest.fixture
def asof(trading_days: list[date]) -> date:
    # Pick a late date so all long-lookback signals have room.
    return trading_days[-1]
