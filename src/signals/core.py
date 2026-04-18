# Core types for the signals layer: SignalSpec dataclass and Panel protocol.
# Signal code depends only on these abstractions, never on a concrete data store.

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import FrozenSet, Literal, Protocol

import polars as pl

Field = Literal["open", "high", "low", "close"]
NativeFreq = Literal["D", "W", "M"]
Sign = Literal[1, -1]

INPUT_TOKENS: frozenset[str] = frozenset(
    {
        "P_adj",
        "OHLC_adj",
        "P_raw",
        "OHLC_raw",
        "V",
        "S",
        "MCap",
        "r_m",
        "r_f",
        "CA",
    }
)


@dataclass(frozen=True)
class SignalSpec:
    """Static metadata for a signal. Declared as a module-level constant."""

    name: str
    native_frequency: NativeFreq
    lookback_days: int
    skip_days: int
    sign: Sign
    min_obs: int
    inputs: FrozenSet[str]
    reference: str

    def __post_init__(self) -> None:
        if not self.inputs.issubset(INPUT_TOKENS):
            unknown = self.inputs - INPUT_TOKENS
            raise ValueError(f"Unknown input tokens: {sorted(unknown)}")
        if self.lookback_days < 0 or self.skip_days < 0 or self.min_obs < 0:
            raise ValueError("lookback_days, skip_days, min_obs must be non-negative")


class Panel(Protocol):
    """Point-in-time data panel. Signal code consumes this, not a concrete store.

    DataFrame methods return a frame indexed by date × ticker unless stated.
    Series methods are indexed by date.
    """

    # Adjusted price system
    def adj(self, field: Field = "close") -> pl.DataFrame: ...
    def log_returns(self, start: date, end: date) -> pl.DataFrame: ...
    def simple_returns(self, start: date, end: date) -> pl.DataFrame: ...

    # Raw price system
    def raw(self, field: Field = "close") -> pl.DataFrame: ...

    # Volume / shares / market cap
    def volume(self, start: date, end: date) -> pl.DataFrame: ...
    def shares(self, start: date, end: date) -> pl.DataFrame: ...
    def mcap(self, asof: date) -> pl.Series: ...
    def mcap_panel(self, start: date, end: date) -> pl.DataFrame: ...

    # Constructed inputs
    def market_return(self, start: date, end: date) -> pl.Series: ...
    def risk_free(self, start: date, end: date) -> pl.Series: ...

    # Corporate actions and universe
    def corp_actions(self) -> pl.DataFrame: ...
    def universe(self, asof: date) -> list[str]: ...
