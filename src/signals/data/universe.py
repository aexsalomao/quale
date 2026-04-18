# Point-in-time universe construction from the corporate actions table.
# See signals_spec.md §1.4.

from __future__ import annotations

from datetime import date

import polars as pl


def eligible_tickers(
    corp_actions: pl.DataFrame,
    asof: date,
    *,
    price_min: float = 5.0,
    seasoning_days: int = 126,
) -> list[str]:
    """Universe snapshot at `asof`: alive, eligible, seasoned common stocks.

    - Excludes tickers whose delisting ex-date is on or before `asof`.
    - Excludes tickers listed within the last `seasoning_days` business days.

    Price-level and common-stock-only filters must be applied by the caller
    against the panel; this function only enforces lifecycle/seasoning.
    """
    delisted = corp_actions.filter(
        (pl.col("event_type") == "delisting") & (pl.col("ex_date") <= asof)
    ).get_column("ticker")
    listings = corp_actions.filter(pl.col("event_type") == "listing")

    alive = (
        listings.filter(pl.col("ex_date") <= asof)
        .get_column("ticker")
        .unique()
        .to_list()
    )
    dead = set(delisted.to_list())

    def _seasoned(ticker: str) -> bool:
        first = (
            listings.filter(pl.col("ticker") == ticker)
            .get_column("ex_date")
            .min()
        )
        if first is None:
            return False
        business_age = (asof - first).days
        return business_age >= seasoning_days

    return sorted(t for t in alive if t not in dead and _seasoned(t))
