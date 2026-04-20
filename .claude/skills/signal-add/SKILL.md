---
name: signal-add
description: Add a new cross-sectional signal to quale in accordance with signals_spec.md — enforce point-in-time correctness, input-token declarations, cross-sectional output shape, and survivorship-bias guards. Use when the user asks to add a signal, port a factor, extend the signal library, or implement something from signals_spec.md.
---

# Add a Signal

Every signal in quale must satisfy the contract in `signals_spec.md`. That spec is the single source of truth — read the relevant section before writing code.

## Read first

1. The section of `signals_spec.md` that defines the signal (Section 4 lists the twelve Tier-1 signals).
2. `signals_spec.md` §1 (Data Model) — the inputs you may consume.
3. `signals_spec.md` §1.6 (Input tokens) — declare which tokens this signal uses.
4. `src/signals/core.py` — the existing signal interface. Match it.
5. `src/signals/windows.py` — window helpers; use them rather than rolling your own.

## Non-negotiable contract

A signal is a pure function that takes a point-in-time panel and returns a cross-sectional score per (ticker, formation date).

### 1. Point-in-time (PIT) correctness

- Every input used at formation date `t` must have been observable on `t` in real time.
- No future bars. No restated fundamentals. No "today's value of market cap" as a proxy for historical.
- If a signal looks back `L` days, it uses bars in `[t - L, t - 1]` (not `[t - L, t]`) unless the spec explicitly allows the `t` bar.

Write a PIT regression test: shift the panel forward by one day, recompute, confirm the value on `t` is unchanged.

### 2. Two price systems

Per `signals_spec.md §1.1`:
- **Adjusted prices** for returns, momentum, reversal, volatility, beta.
- **Raw prices** for overnight-return decomposition and corporate-action-sensitive calculations.
- If the signal uses both, verify the reconciliation identity holds on the input panel before computing.

### 3. Corporate actions (`CA` table)

If the signal depends on dividends, splits, spinoffs, or delistings, consume them from the `CA` table — never reconstruct from price jumps.

### 4. Market cap (`MCap`)

- Prefer the vendor-supplied `MCap` column. Fallback to `P_raw * S` only when `MCap` is missing, and log the fallback.
- Never restate `MCap` using current shares outstanding.

### 5. Point-in-time universe

- Filter the input panel to the per-formation-date universe snapshot (`signals_spec.md §1.4`).
- Never filter using "tickers still alive today" — that's survivorship bias.
- A signal computed without a PIT universe must explicitly take `universe: pl.DataFrame` as a required argument.

### 6. Delisting returns

- Use the `CA`-supplied delisting return if present. Otherwise Shumway (1997) default: `-30%` for performance-related delistings, `0%` otherwise.
- Record the choice per-backtest via a signal parameter (default to the Shumway convention).

## Output shape

A signal returns a `pl.LazyFrame` with columns:

```
formation_date: pl.Date    # the date at which the score is known
ticker:         pl.Utf8
score:          pl.Float64  # raw signal value before cross-sectional ranking
```

- Scores are cross-sectionally interpretable on each `formation_date` — comparing across dates without re-ranking is undefined.
- Missing `(formation_date, ticker)` pairs mean the signal abstains on that stock on that date. Do **not** impute.
- Emit `NaN` only when the signal is mathematically undefined on available data (e.g., volatility with `< 2` observations). Document when `NaN` can appear.

## Input-token declaration

Every signal module exposes:

```python
INPUTS: frozenset[str] = frozenset({"P_adj", "P_raw", "CA", "MCap", "Universe", ...})
```

Listing only tokens from `signals_spec.md §1.6`. A signal that reads any token **not** in `INPUTS` is a bug.

## Tests (this is where bugs hide in signals)

Mirror `src/signals/<signal_name>.py` → `tests/signals/test_<signal_name>.py`. Required:

1. **Known-input, known-output.** Hand-construct a 3-ticker × 10-day panel and assert the exact score vector on the last formation date.
2. **PIT regression.** Shift the panel forward one day; scores on overlapping dates must match.
3. **Survivorship-bias guard.** Include a delisted ticker in the panel; assert it appears with a valid score on its live dates and disappears (or uses the delisting return) afterward.
4. **Corporate-action handling.** Include a split ex-date in the panel; assert the signal does not produce a spurious extreme score on that date.
5. **Cross-sectional shape.** On each formation date, scores should have at least 2 non-null values (otherwise cross-sectional ranking is meaningless — the signal should abstain).
6. **Edge cases.** Empty panel, single-ticker panel, all-NaN window, universe of 1 → handle gracefully (empty output is fine; crash is not).
7. **No network, no filesystem outside `tmp_path`, no `time.sleep`.** Project testing rules apply.

## Integration

- Register the signal in `src/signals/signals/__init__.py` (or wherever the registry lives — match the existing pattern).
- Add a docstring linking back to the spec section: `"""See signals_spec.md §4.X."""`.
- Update any signal-catalog doc or README table that enumerates available signals.

## Checklist

- [ ] Spec section identified and linked in the docstring.
- [ ] `INPUTS` declared, tokens valid per §1.6.
- [ ] Function is pure, returns a `pl.LazyFrame` with `formation_date`, `ticker`, `score`.
- [ ] PIT regression test passes.
- [ ] Survivorship-bias and corporate-action tests pass.
- [ ] Cross-sectional non-null test passes.
- [ ] Registered in the signal registry.
- [ ] `uv run ruff check && uv run ruff format --check && uv run mypy --strict src && uv run pytest` all green.

## What not to do

- Don't use pandas. Polars-first, lazy where possible (global rule).
- Don't "fix" a spec ambiguity by guessing — ask the user. `signals_spec.md` is the contract.
- Don't filter survivors out by joining against "tickers active today." Use the PIT universe snapshot.
- Don't use `MCap` restated to current shares outstanding. That's a lookahead.
- Don't impute missing scores with the cross-sectional mean. Abstain (drop the row) or emit `NaN` with documentation.
- Don't let the signal reach into `P_raw` unless §1.1 says it should. The two-price-system split is load-bearing.
