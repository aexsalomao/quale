# Calendar-aware rolling-window helpers. All business-day arithmetic goes through quando.

from __future__ import annotations

from datetime import date

import quando as q


def window_start(asof: date, lookback_days: int, cal: str | None = None) -> date:
    """First business day of a lookback window of `lookback_days` ending at `asof`.

    See signals_spec.md §2 (native frequency & cross-sectional standardization).
    """
    start = q.add_business_days(asof, -(lookback_days - 1), cal=cal)
    return _as_date(start)


def skip_before(asof: date, skip_days: int, cal: str | None = None) -> date:
    """Business day `skip_days` before `asof`. Used for the 1-day STR skip and the
    21-day skip in 12-1 momentum."""
    return _as_date(q.add_business_days(asof, -skip_days, cal=cal))


def _as_date(value: object) -> date:
    # quando returns datetime; signal code works in calendar-date space.
    if isinstance(value, date) and not hasattr(value, "hour"):
        return value
    return value.date()  # type: ignore[attr-defined]
