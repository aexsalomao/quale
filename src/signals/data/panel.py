# Concrete in-memory Panel. Reads dual price systems (adjusted + raw) plus CA table.
# Signals consume the Panel protocol; this module is the reference implementation.

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

import numpy as np
import polars as pl

from signals.core import Field


@dataclass(frozen=True)
class InMemoryPanel:
    """Reference Panel implementation over in-memory polars frames.

    Frames are wide: one `date` column (dtype Date) + one column per ticker.
    """

    prices_adj: pl.DataFrame  # OHLC adjusted, long-format: date, ticker, open, high, low, close
    prices_raw: pl.DataFrame  # OHLC raw, long-format: date, ticker, open, high, low, close
    volumes: pl.DataFrame  # date, ticker, volume
    shares_outstanding: pl.DataFrame  # date, ticker, shares
    market_cap: pl.DataFrame  # date, ticker, mcap
    market_return_series: pl.DataFrame  # date, r_m
    risk_free_series: pl.DataFrame  # date, r_f
    corp_actions_table: pl.DataFrame  # ticker, ex_date, event_type, factor, ...
    universe_snapshots: dict[date, list[str]]

    # ---- price system helpers ----

    def _wide(self, src: pl.DataFrame, field: str) -> pl.DataFrame:
        return src.pivot(values=field, index="date", on="ticker").sort("date")

    def adj(self, field: Field = "close") -> pl.DataFrame:
        return self._wide(self.prices_adj, field)

    def raw(self, field: Field = "close") -> pl.DataFrame:
        return self._wide(self.prices_raw, field)

    def _slice(self, df: pl.DataFrame, start: date, end: date) -> pl.DataFrame:
        return df.filter((pl.col("date") >= start) & (pl.col("date") <= end))

    def simple_returns(self, start: date, end: date) -> pl.DataFrame:
        close = self.adj("close")
        ticker_cols = [c for c in close.columns if c != "date"]
        ret = close.with_columns(
            [(pl.col(c) / pl.col(c).shift(1) - 1).alias(c) for c in ticker_cols]
        )
        return self._slice(ret, start, end)

    def log_returns(self, start: date, end: date) -> pl.DataFrame:
        close = self.adj("close")
        ticker_cols = [c for c in close.columns if c != "date"]
        ret = close.with_columns(
            [(pl.col(c) / pl.col(c).shift(1)).log().alias(c) for c in ticker_cols]
        )
        return self._slice(ret, start, end)

    # ---- volume / shares / mcap ----

    def volume(self, start: date, end: date) -> pl.DataFrame:
        wide = self._wide(self.volumes, "volume")
        return self._slice(wide, start, end)

    def shares(self, start: date, end: date) -> pl.DataFrame:
        wide = self._wide(self.shares_outstanding, "shares")
        return self._slice(wide, start, end)

    def mcap_panel(self, start: date, end: date) -> pl.DataFrame:
        wide = self._wide(self.market_cap, "mcap")
        return self._slice(wide, start, end)

    def mcap(self, asof: date) -> pl.Series:
        row = self.market_cap.filter(pl.col("date") == asof)
        if row.height == 0:
            raise KeyError(f"No market cap on {asof}")
        return pl.Series(name="mcap", values=row.select("mcap").to_numpy().ravel())

    # ---- constructed inputs ----

    def market_return(self, start: date, end: date) -> pl.Series:
        df = self.market_return_series.filter(
            (pl.col("date") >= start) & (pl.col("date") <= end)
        ).sort("date")
        return df.get_column("r_m")

    def risk_free(self, start: date, end: date) -> pl.Series:
        df = self.risk_free_series.filter(
            (pl.col("date") >= start) & (pl.col("date") <= end)
        ).sort("date")
        return df.get_column("r_f")

    # ---- corporate actions and universe ----

    def corp_actions(self) -> pl.DataFrame:
        return self.corp_actions_table

    def universe(self, asof: date) -> list[str]:
        if asof not in self.universe_snapshots:
            raise KeyError(f"No universe snapshot for {asof}")
        return list(self.universe_snapshots[asof])


def pivot_wide(long_df: pl.DataFrame, value_col: str) -> pl.DataFrame:
    """Utility: pivot a long frame (date, ticker, value) to wide (date × ticker)."""
    return long_df.pivot(values=value_col, index="date", on="ticker").sort("date")


def to_numpy_matrix(wide: pl.DataFrame) -> tuple[list[str], np.ndarray]:
    """Extract ticker columns and a numeric matrix (dates × tickers) from a wide frame."""
    tickers = [c for c in wide.columns if c != "date"]
    mat = wide.select(tickers).to_numpy()
    return tickers, mat
