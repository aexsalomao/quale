# Size (Fama & French 1992). See signals_spec.md §4.9.

from __future__ import annotations

from datetime import date

import numpy as np
import polars as pl

from signals.core import Panel, SignalSpec

SPEC = SignalSpec(
    name="SIZE",
    native_frequency="M",
    lookback_days=1,
    skip_days=0,
    sign=-1,
    min_obs=1,
    inputs=frozenset({"MCap"}),
    reference="fama_french_1992",
)


def compute(panel: Panel, asof: date, cal: str | None = None) -> pl.Series:
    """log(MCap_t). Point-in-time at formation date. See §4.9."""
    mcap = panel.mcap(asof)
    values = np.where(mcap.to_numpy() > 0, np.log(mcap.to_numpy()), np.nan)
    return pl.Series(name=SPEC.name, values=values)
