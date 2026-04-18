# Cap-weighted market return construction. See signals_spec.md §5.1.

from __future__ import annotations

from datetime import date

import polars as pl


def cap_weighted_market_return(
    simple_returns: pl.DataFrame,
    mcap_panel: pl.DataFrame,
    delistings_by_date: dict[date, set[str]] | None = None,
) -> pl.DataFrame:
    """Daily cap-weighted return across the universe.

    Weights use lagged mcap (day d-1) against day-d returns to avoid lookahead.
    Stocks flagged delisted with ex-date ≤ d are excluded from day-d's sum.

    Returns a frame with columns [date, r_m].
    """
    ticker_cols = [c for c in simple_returns.columns if c != "date"]
    mcap_lag = mcap_panel.with_columns(
        [pl.col(c).shift(1).alias(c) for c in ticker_cols if c in mcap_panel.columns]
    )

    joined = simple_returns.join(mcap_lag, on="date", how="inner", suffix="_w")
    rows: list[tuple[date, float]] = []
    for row in joined.iter_rows(named=True):
        d = row["date"]
        excluded = delistings_by_date.get(d, set()) if delistings_by_date else set()
        num = 0.0
        den = 0.0
        for tkr in ticker_cols:
            if tkr in excluded:
                continue
            w = row.get(f"{tkr}_w")
            r = row.get(tkr)
            if w is None or r is None:
                continue
            num += w * r
            den += w
        rows.append((d, num / den if den > 0 else float("nan")))

    return pl.DataFrame(rows, schema=["date", "r_m"], orient="row")
