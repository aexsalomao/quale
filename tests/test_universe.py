# Point-in-time universe: no ticker with a delisting ex-date ≤ asof may appear.

from __future__ import annotations

from datetime import date

import polars as pl

from signals.data.universe import eligible_tickers


def test_delisted_ticker_is_excluded() -> None:
    ca = pl.DataFrame(
        [
            {"ticker": "AAA", "ex_date": date(2020, 1, 1), "event_type": "listing", "factor": 0.0},
            {"ticker": "BBB", "ex_date": date(2020, 1, 1), "event_type": "listing", "factor": 0.0},
            {"ticker": "BBB", "ex_date": date(2022, 6, 1), "event_type": "delisting", "factor": 0.0},
        ]
    )
    out = eligible_tickers(ca, asof=date(2023, 1, 1), seasoning_days=0)
    assert "AAA" in out
    assert "BBB" not in out
