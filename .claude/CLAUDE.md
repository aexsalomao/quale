# CLAUDE.md

Instructions for Claude Code working in this repository. Read this file fully before making any change. Read `signals_spec.md` before implementing or modifying any signal.

---

## 1. What this repo is

A library of cross-sectional equity signals (momentum, reversal, volatility, liquidity, issuance, seasonality) implemented as pure functions over a point-in-time data panel. Used as the signal-generation layer of a backtesting pipeline. Daily data only.

Scope at steady state is the twelve Tier 1 signals enumerated in `signals_spec.md`. Tier 2 signals (Corwin–Schultz spread, range-based volatility estimators, long-term reversal, calendar effects) are documented there but deferred.

## 2. Canonical references

- **`signals_spec.md`** is the source of truth for every signal: formula, inputs, parameters, sign convention, implementation notes. If the spec and the code disagree, **the spec is right and the code is wrong.** Update the spec first, in a separate commit, before changing a signal's math.
- **`quando`** (imported as `q`) is the source of truth for all calendar and time arithmetic. Never use bare `datetime`, `pd.Timedelta`, `pd.bdate_range`, or hand-rolled business-day math — they don't respect the exchange calendar and introduce the exact lookahead bugs this pipeline is designed to prevent.

## 3. Stack

- **Python 3.11+**, managed by `uv`. Do not commit `requirements.txt`; use `pyproject.toml` and `uv.lock`.
- **polars** for all tabular data. pandas is not a dependency; do not import it.
- **numpy** for linear algebra inside signal computations (regressions, ordering statistics).
- **quando** (`import quando as q`) for every date, calendar, lag, and offset operation.
- **pytest** for tests. **ruff** for linting and formatting. **mypy --strict** for type checking. **pytest-benchmark** for perf regressions on hot signals (BAB, CEI).

Commands:

```bash
uv sync                                    # install dev deps
uv run pytest                              # full test suite
uv run pytest tests/signals/test_ivol.py   # single signal
uv run ruff check && uv run ruff format    # lint + format
uv run mypy src                            # type check
```

Any new subcommand that's worth running twice goes in `justfile` (preferred) or `Makefile`.

## 4. Repo layout

```
signals/
├── CLAUDE.md                  # this file
├── signals_spec.md            # signal definitions (source of truth)
├── pyproject.toml
├── uv.lock
├── src/
│   └── signals/
│       ├── __init__.py
│       ├── core.py            # SignalSpec, Panel protocol, base types
│       ├── data/
│       │   ├── panel.py       # concrete Panel implementation(s)
│       │   ├── universe.py    # point-in-time universe from CA table
│       │   ├── market.py      # r_m construction
│       │   └── reconcile.py   # two-price-system reconciliation test
│       ├── windows.py         # rolling-window helpers (calendar-aware, via q)
│       └── signals/
│           ├── mom_12_1.py
│           ├── reversal.py       # STR (file name avoids `str` collision)
│           ├── fifty_two_high.py # FH
│           ├── ivol.py
│           ├── bab.py
│           ├── max_ret.py        # MAX (avoids `max` collision)
│           ├── illiq.py
│           ├── turnover.py
│           ├── size.py
│           ├── cei.py
│           ├── overnight.py
│           └── seasonality.py
└── tests/
    ├── conftest.py            # fixtures: synthetic panels, fake CA table
    ├── test_data_model.py
    ├── test_reconciliation.py
    ├── test_universe.py
    └── signals/
        ├── test_mom_12_1.py
        └── ... (one per signal, 1:1 with src/signals/signals/)
```

Adding a new signal touches exactly four places: a new file in `src/signals/signals/`, a registration in `src/signals/__init__.py`, a new test file in `tests/signals/`, and an entry in `signals_spec.md`. Anything more means the design is wrong.

## 5. Signal module anatomy

Every signal file has the same shape. Use this as a literal template:

```python
# src/signals/signals/mom_12_1.py
"""12-1 momentum (Jegadeesh & Titman 1993)."""

from __future__ import annotations

import numpy as np
import polars as pl
import quando as q

from signals.core import Panel, SignalSpec

SPEC = SignalSpec(
    name="MOM_12_1",
    native_frequency="M",
    lookback_days=252,
    skip_days=21,
    sign=+1,
    min_obs=200,
    inputs=frozenset({"P_adj"}),
    reference="jegadeesh_titman_1993",
)


def compute(panel: Panel, asof: q.Date, cal: q.Calendar | None = None) -> pl.Series:
    """Return cumulative log return from t-12m to t-1m, skip-1m convention.

    See signals_spec.md §4.1 for the formula and sign convention.
    """
    d_12 = q.to_business_days(asof, -SPEC.lookback_days, cal=cal)
    d_1 = q.to_business_days(asof, -SPEC.skip_days, cal=cal)

    log_ret = panel.log_returns(start=d_12, end=d_1)  # (date × ticker)
    n_obs = log_ret.count()                            # per-ticker observation count
    total = log_ret.sum()                              # sum of log returns per ticker

    return total.where(n_obs >= SPEC.min_obs)          # NaN where below min_obs
```

Hard rules for every signal module:

1. The module exposes exactly two public names: `SPEC` and `compute`. Nothing else.
2. `SPEC` is a module-level constant, never recomputed.
3. `compute` is pure: no file I/O, no network, no logging side effects, no mutation of `panel`.
4. All time arithmetic goes through `quando`. `q.to_business_days(asof, -N, cal=cal)` is the idiom for "N trading days before asof on calendar cal." Never compute business-day offsets manually.
5. Signal math uses polars expressions or numpy on extracted arrays. Do not iterate tickers in Python.
6. Tickers with fewer than `SPEC.min_obs` valid observations return NaN. Never impute. Never forward-fill inside the signal.
7. Raw signal values only. Do not rank, do not winsorize, do not z-score. Those are consumer-layer concerns.

## 6. The Panel protocol

The data layer is abstracted behind a `Panel` protocol. Signal code consumes the protocol, not a concrete implementation. Swapping the backing store (parquet, arrow, in-memory, SQL) never touches signal code.

```python
# src/signals/core.py
from typing import Protocol, Literal
import polars as pl
import quando as q

Field = Literal["open", "high", "low", "close"]


class Panel(Protocol):
    # Adjusted price system (returns, momentum, volatility)
    def adj(self, field: Field = "close") -> pl.DataFrame: ...
    def log_returns(self, start: q.Date, end: q.Date) -> pl.DataFrame: ...
    def simple_returns(self, start: q.Date, end: q.Date) -> pl.DataFrame: ...

    # Raw price system (overnight, microstructure)
    def raw(self, field: Field = "close") -> pl.DataFrame: ...

    # Volume, shares, market cap
    def volume(self) -> pl.DataFrame: ...
    def shares(self) -> pl.DataFrame: ...
    def mcap(self) -> pl.DataFrame: ...

    # Constructed inputs
    def market_return(self) -> pl.Series: ...
    def risk_free(self) -> pl.Series: ...

    # Corporate actions and universe
    def corp_actions(self) -> pl.DataFrame: ...
    def universe(self, asof: q.Date) -> list[str]: ...
```

Each DataFrame returned by a Panel method is indexed by date (row) × ticker (column) unless stated otherwise. Series are indexed by date.

Concrete implementations live in `src/signals/data/panel.py`. The initial implementation reads from parquet; future implementations (streaming, arrow-IPC) should conform to the same protocol with no signal-code changes.

## 7. Conventions

**Naming.** Module names match signal names from the spec, lowercased, with `_` for separators. Collisions with Python built-ins (`str`, `max`) are resolved by suffixing (`reversal.py`, `max_ret.py`), not prefixing.

**Types.** Everything is typed. `mypy --strict` must pass. Use `pl.Series`, `pl.DataFrame`, `np.ndarray` with dtype parameters where possible. `Any` is a code smell; justify it in a comment when unavoidable.

**Imports.** Standard library, then third-party, then local. No wildcard imports. No circular imports between `src/signals/signals/` and `src/signals/data/`.

**Error handling.** Fail loudly. Raise `ValueError` for bad inputs, `KeyError` for missing tickers, `RuntimeError` for invariant violations. Never use bare `assert` for validation — assertions are stripped under `-O` and will silently disable checks in production.

**Determinism.** Use stable sorts (polars is stable by default; numpy's `kind="stable"`). No dict-iteration-order dependencies. No unseeded randomness anywhere.

**No globals.** No module-level state beyond `SPEC`. Configuration flows through function arguments or the `Panel`.

**Docstrings.** Every public function has a one-line summary followed by a reference to the relevant section of `signals_spec.md`. No duplicating the formula in the docstring — the spec is the source of truth.

## 8. Testing

Every signal has a dedicated test file. Minimum coverage per signal:

1. **Spec conformance.** Assert `SPEC.inputs`, `SPEC.lookback_days`, `SPEC.sign` match the summary table in `signals_spec.md`. This catches drift.
2. **Synthetic panel with known answer.** Construct a small panel (5–10 tickers, 300 days) where the expected signal value is computable by hand, and verify `compute()` returns it within floating-point tolerance.
3. **Missing-data behavior.** A ticker with insufficient observations returns NaN. A ticker with no data returns NaN. No exceptions raised.
4. **Determinism.** Calling `compute()` twice on the same inputs returns identical results.

Template:

```python
# tests/signals/test_mom_12_1.py
import polars as pl
import pytest
import quando as q

from signals.signals import mom_12_1


def test_spec_matches_signals_spec_md():
    assert mom_12_1.SPEC.name == "MOM_12_1"
    assert mom_12_1.SPEC.sign == +1
    assert mom_12_1.SPEC.lookback_days == 252
    assert mom_12_1.SPEC.skip_days == 21
    assert mom_12_1.SPEC.inputs == frozenset({"P_adj"})


def test_handcrafted_panel(synthetic_panel_12m):
    result = mom_12_1.compute(synthetic_panel_12m, asof=q.Date(2023, 12, 29))
    # expected values computed by hand in the fixture docstring
    expected = pl.Series([0.15, -0.08, 0.22, None])
    assert_series_close(result, expected, atol=1e-10)


def test_nan_below_min_obs(sparse_panel):
    result = mom_12_1.compute(sparse_panel, asof=q.Date(2023, 12, 29))
    assert result.null_count() > 0


def test_deterministic(synthetic_panel_12m):
    asof = q.Date(2023, 12, 29)
    r1 = mom_12_1.compute(synthetic_panel_12m, asof=asof)
    r2 = mom_12_1.compute(synthetic_panel_12m, asof=asof)
    assert r1.equals(r2)
```

Global tests (not per-signal):

- **Two-price-system reconciliation.** The identity in `signals_spec.md §1.1` must hold for every (ticker, day) in the test fixture's corporate-actions table.
- **Universe point-in-time.** `panel.universe(asof=t)` never contains a ticker whose delisting date precedes `t`.
- **Market return excludes delisted.** `panel.market_return()` weights sum to 1 and exclude same-day delistings.

Property-based tests using `hypothesis` are welcome for invariants (log returns sum to cumulative log return, percentile ranks lie in (−0.5, 0.5], etc.) but not required for MVP.

## 9. Workflow when adding or modifying a signal

1. **Edit `signals_spec.md` first.** Any change to a formula, lookback, sign, or input set goes into the spec in its own commit. PR description references the academic source.
2. **Implement in `src/signals/signals/<name>.py`** following the template in §5.
3. **Register** in `src/signals/__init__.py` (a flat registry mapping name → module).
4. **Test** in `tests/signals/test_<name>.py` at minimum the four cases in §8.
5. **Run** `uv run pytest && uv run ruff check && uv run mypy src`. All three must pass.
6. **Commit** with a message of the form `signal(<name>): <verb> <what>` (e.g., `signal(mom_12_1): add initial implementation`).

## 10. Things not to do

- **Do not add signals not listed in `signals_spec.md`.** If a new signal is worth adding, the spec gets updated first, in a separate PR.
- **Do not combine two signals in one module**, even if they share code. Duplicate the shared lines or factor into `src/signals/windows.py`.
- **Do not write custom date arithmetic.** `q.to_business_days`, `q.to_month_end`, `q.calendar(...)` cover it.
- **Do not import pandas.** polars only.
- **Do not impute missing data inside a signal.** The signal layer returns NaN and stops.
- **Do not rank or winsorize inside a signal.** Raw values only. The consumer layer decides.
- **Do not use global state, class-level mutable defaults, or `functools.lru_cache` on signal functions.** Signals are pure by contract.
- **Do not use `assert` for validation.** Use explicit exceptions.
- **Do not add a new dependency without updating `pyproject.toml` and justifying it** in the PR description. The dependency footprint is polars + numpy + quando + dev tools. Anything else requires a conversation.
- **Do not edit historical commit messages, rebase main, or force-push shared branches.**

## 11. When to ask instead of guessing

- The spec and an academic source disagree on a formula. Ask; do not pick.
- A signal's behavior on a corner case (single ticker, empty universe, constant price series) isn't specified. Ask, and add the answer to the spec.
- A test fails in a way that suggests the spec is wrong rather than the code. Ask before "fixing" the test.
- A dependency upgrade changes signal output by more than 1e-10. Stop, document, ask.
- The user requests a change that conflicts with these rules. Flag the conflict explicitly; do not silently comply.

## 12. Known gaps

Items deferred but on the horizon, in rough priority order:

- **`validation.md`** — benchmarking harness against Chen–Zimmermann's Open Source Asset Pricing panel. Not yet prioritized.
- **Tier 2 signals** — Corwin–Schultz spread, Parkinson/Garman-Klass/Rogers-Satchell/Yang-Zhang range vol, long-term reversal, overnight/intraday decomposition extensions.
- **Delisting return table loader** — current CA table is schematic; a real loader with Shumway-default fallbacks is needed before live backtests.
- **International universe** — US-only for now; spec notes cross-listing handling as an open question.

When picking up one of these, update this section and open a spec-first PR.
