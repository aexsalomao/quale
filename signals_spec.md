# Signals Specification

Tier 1 signal definitions for a daily-frequency cross-sectional equity backtest. Inputs are OHLCV, shares outstanding, firm-level market capitalization, and a corporate-actions event table. This spec covers twelve price- and volume-based signals; fundamentals-driven signals (value, profitability, investment, analyst) are out of scope.

---

## 1. Data Model

Before any signal can be computed, the input layer must provide the following. Each signal in Section 4 explicitly declares which of these it consumes.

### 1.1 Two price systems

Two synchronized price series are maintained:

- **Adjusted prices** — split- and dividend-adjusted total-return prices. Used for any quantity where continuous economic return is what matters: returns, momentum, reversal, volatility, beta.
  - $P_{i,d}^{\text{adj}},\; O_{i,d}^{\text{adj}},\; H_{i,d}^{\text{adj}},\; L_{i,d}^{\text{adj}}$
- **Raw prices** — as-quoted prices on each trading day, not adjusted for subsequent splits or dividends. Used for overnight-return decomposition and for any signal where the close-to-open corporate-action gap must be handled explicitly.
  - $P_{i,d}^{\text{raw}},\; O_{i,d}^{\text{raw}},\; H_{i,d}^{\text{raw}},\; L_{i,d}^{\text{raw}}$

When a signal uses both, the two must reconcile to the adjusted daily return:
$$1 + r_{i,d} \;=\; \frac{O_{i,d}^{\text{raw}}}{P_{i,d-1}^{\text{raw}} \cdot (1 + f_{i,d})} \cdot \frac{P_{i,d}^{\text{raw}}}{O_{i,d}^{\text{raw}}}$$
up to precision, where $f_{i,d}$ is the combined split and dividend adjustment factor for corporate actions with ex-date $d$.

A data-layer reconciliation test must verify this identity over the full history before the signals layer is trusted.

### 1.2 Corporate actions table (`CA`)

Required auxiliary input. One row per (ticker, ex-date):

- event type: split, cash dividend, stock dividend, spinoff, ticker change, merger, delisting
- ex-date
- adjustment factor $f_{i,d}$
- cash amount (dividends) or ratio (splits)
- delisting return (if applicable)

This table is what makes the two price systems reconcilable, enables correct overnight-return handling, and supports point-in-time universe tracking.

### 1.3 Market capitalization (`MCap`)

$\text{MCap}_{i,d}$ — vendor-supplied firm-level market capitalization on day $d$. Required to be point-in-time: it must reflect shares outstanding and price as known on day $d$, not retroactively restated. Preferred over reconstructing $P \cdot S$ because it sidesteps class-level aggregation and shares-outstanding lag.

Fallback if `MCap` is unavailable: $P_{i,d}^{\text{raw}} \cdot S_{i,d}$. Where both are available, reconciliation within a few basis points is required; persistent gaps are a data-quality flag.

### 1.4 Point-in-time universe

At each formation date $t$, the investable universe is the set of tickers that were alive and eligible on $t$, as observed in real time on $t$ — not the set still alive on the analysis date. Constructing this requires listing and delisting dates from `CA`, exchange flags, and share-class identifiers.

A universe snapshot per formation date is a required preprocessing artifact. Backtests that skip this step have survivorship bias that will silently inflate cross-sectional Sharpe ratios.

### 1.5 Delisting returns

When a ticker disappears, the return on its last observation must be computed against the delisting return (cash distribution, acquisition price, or liquidation proceeds) supplied by `CA`, not imputed as missing.

If `CA` lacks explicit delisting returns, the default is $-30\%$ for performance-related delistings (code-based) and $0\%$ otherwise, per Shumway (1997). The choice is recorded per-backtest.

### 1.6 Input tokens

Each signal declares its inputs from this set:

| Token | Meaning |
|---|---|
| `P_adj`, `OHLC_adj` | Adjusted close / OHLC |
| `P_raw`, `OHLC_raw` | Raw close / OHLC |
| `V` | Share volume |
| `S` | Shares outstanding |
| `MCap` | Market cap |
| `r_m` | Constructed market return (§5.1) |
| `r_f` | Risk-free rate (may be zero) |
| `CA` | Corporate actions table |

---

## 2. Conventions

### Notation

- $r_{i,d} = P_{i,d}^{\text{adj}}/P_{i,d-1}^{\text{adj}} - 1$ — simple daily return (adjusted).
- $\rho_{i,d} = \log(1 + r_{i,d})$ — log daily return.
- $r_{m,d}$ — cap-weighted universe return (§5.1).
- $r_{f,d}$ — risk-free rate (exogenous; zero is acceptable for cross-sectional ranking).
- $r_{i,\,d\to d'}$ — cumulative simple return from $d$ to $d'$.
- $t$ — signal as-of date (end of day on trading day $t$).

### Sign convention

Every signal is scored so that a higher raw value implies higher expected future return after sign adjustment. Signals marked with sign $(-)$ must be negated before ranking.

### Publication lag

All twelve signals use only price, volume, shares, and market cap, so the publication lag is one trading day: a signal with as-of date $t$ is used to form positions on day $t+1$.

### Native frequency vs. rebalance cadence

Each signal declares a **native frequency** — the horizon over which its information content is concentrated. The backtest layer chooses the rebalance cadence, which may equal or exceed the native frequency.

| Signal | Native frequency |
|---|---|
| STR, ON | daily / weekly |
| MAX, IVOL, ILLIQ, TURN, SEAS | monthly |
| MOM_12_1, FH, BAB, SIZE, CEI | monthly |

Default rebalance cadence for this spec is monthly (last trading day), compatible with all twelve signals and consistent with the literature. Daily variants of STR and ON are specified per-backtest, not here.

### Universe filters (applied before signal scoring)

- Common stocks only (exclude ADRs, ETFs, REITs, closed-end funds unless explicitly included).
- Price $\geq \$5$ at formation date (report robustness without the filter).
- Listed on primary exchange for $\geq 6$ months (seasoning).
- Non-missing inputs over the full lookback window, subject to per-signal minimum-observation requirements.

### Cross-sectional standardization

The signal module returns **raw values** $s_{i,t}$. Ranking and winsorization happen in the consumer layer, which chooses among:

- **Raw value** — preserves economic magnitude and signal decay; appropriate for factor-return regressions, attribution, and diagnostics.
- **Percentile rank** $z_{i,t} = \text{rank}(s_{i,t})/(N_t+1) - 0.5 \in (-0.5, 0.5)$ — scale-free and outlier-robust; appropriate for portfolio construction and for combining signals of incommensurable units.
- **Winsorized z-score** $w_{i,t} = \text{clip}((s_{i,t} - \bar{s}_t)/\sigma_{s,t},\, -3,\, 3)$ — intermediate option that preserves magnitude in the non-extreme range.

Separating the signal layer from the standardization layer preserves economic magnitude for diagnostics while still allowing consumers to rank.

---

## 3. Summary Table

| # | Signal | Family | Lookback | Sign | Inputs | Primary reference |
|---|--------|--------|----------|------|--------|-------------------|
| 1 | 12-1 Momentum | Momentum | 12m, skip 1m | $+$ | `P_adj` | Jegadeesh & Titman (1993) |
| 2 | Short-Term Reversal | Reversal | 1m, skip 1d | $-$ | `P_adj` | Jegadeesh (1990) |
| 3 | 52-Week High | Momentum | 252d | $+$ | `P_adj` | George & Hwang (2004) |
| 4 | Idiosyncratic Volatility | Risk | 21d daily | $-$ | `P_adj`, `r_m`, `r_f` | Ang et al. (2006) |
| 5 | Betting Against Beta | Risk | 1y / 5y | $-$ | `P_adj`, `r_m`, `r_f` | Frazzini & Pedersen (2014) |
| 6 | MAX | Risk / lottery | 21d daily | $-$ | `P_adj` | Bali, Cakici & Whitelaw (2011) |
| 7 | Amihud Illiquidity | Liquidity | 21d–252d | $+$ | `P_adj`, `P_raw`, `V` | Amihud (2002) |
| 8 | Turnover | Liquidity | 21d | $-$ | `V`, `S` | Datar, Naik & Radcliffe (1998) |
| 9 | Size | Size | 1d | $-$ | `MCap` | Fama & French (1992) |
| 10 | Composite Equity Issuance | Issuance | 5y | $-$ | `MCap`, `P_adj` | Daniel & Titman (2006) |
| 11 | Overnight Return | Behavioral | 21d | $+$ | `OHLC_raw`, `CA` | Lou, Polk & Skouras (2019) |
| 12 | Same-Month Seasonality | Seasonality | 10–20 years | $+$ | `P_adj` | Heston & Sadka (2008) |

---

## 4. Signal Definitions

### 1. 12-1 Momentum (MOM_12_1)

**Inputs.** `P_adj`.

**Definition.** Cumulative return from 12 months ago to 1 month ago. The one-month skip removes bid-ask bounce and short-term reversal contamination.

**Formula.** Use log returns internally for numerical stability:
$$\text{MOM}_{i,t} \;=\; \sum_{d = d_{12}+1}^{d_{1}} \rho_{i,d}$$

where $d_k$ is the last trading day of the month $k$ months before $t$.

**Parameters.** Lookback 252 trading days, skip 21 trading days, minimum 200 valid observations.

**Sign.** $(+)$ — past winners continue.

---

### 2. Short-Term Reversal (STR)

**Inputs.** `P_adj`.

**Definition.** Return over the previous month, with a one-day skip to remove the formation-day close from the signal.

**Formula.**
$$\text{STR}_{i,t} \;=\; \prod_{d = t-21}^{t-1} (1 + r_{i,d}) - 1$$

**Parameters.** Lookback 21 trading days, skip 1 trading day, minimum 18 valid observations.

**Sign.** $(-)$ — last month's winners reverse.

**Implementation note.** The 1-day skip is encoded in the formula and is not optional. It is distinct from the execution-lag skip handled at the backtest layer; the purpose is to prevent the day-$t$ close from mechanically dominating the signal used to form positions at day $t+1$.

---

### 3. 52-Week High (FH)

**Inputs.** `P_adj`.

**Definition.** Current price as a fraction of its 52-week maximum.

**Formula.**
$$\text{FH}_{i,t} \;=\; \frac{P_{i,t}^{\text{adj}}}{\max_{s \in [t-251,\, t]} P_{i,s}^{\text{adj}}}$$

Values lie in $(0, 1]$, with $\text{FH}_{i,t} = 1$ for stocks at their 52-week high.

**Parameters.** Lookback 252 trading days, minimum 200 valid observations.

**Sign.** $(+)$ — proximity to 52-week high predicts higher returns (anchoring / underreaction to good news; George & Hwang 2004).

---

### 4. Idiosyncratic Volatility (IVOL)

**Inputs.** `P_adj`, `r_m`, `r_f`.

**Definition.** Standard deviation of daily CAPM residuals over the prior month.

**Formula.** Estimate by OLS over $d \in [t-20,\, t]$:
$$r_{i,d} - r_{f,d} = \alpha_i + \beta_i\,(r_{m,d} - r_{f,d}) + \varepsilon_{i,d}$$

Then:
$$\text{IVOL}_{i,t} \;=\; \sqrt{\frac{1}{T-2} \sum_{d=t-20}^{t} \hat{\varepsilon}_{i,d}^{\,2}}$$

**Parameters.** Lookback 21 trading days, minimum 15 valid observations.

**Sign.** $(-)$ — the "IVOL puzzle": high idiosyncratic volatility underperforms.

**Implementation note.** CAPM residuals are used (not Fama–French 3-factor) because value and profitability factors cannot be built from the inputs in scope. This matches Ang et al. (2006) Table 6's CAPM specification and is the version most directly comparable to Chen–Zimmermann's published panel. With `MCap` available, an internal SMB factor can be layered in as a robustness check (§5.3); HML is not constructible.

---

### 5. Betting Against Beta (BAB)

**Inputs.** `P_adj`, `r_m`, `r_f`.

**Definition.** Negative of shrunken CAPM beta, with beta decomposed into a correlation (long window) and a volatility ratio (short window).

**Formula.** Estimate:
$$\hat{\beta}_{i,t}^{\text{TS}} \;=\; \hat{\rho}_{i,t} \cdot \frac{\hat{\sigma}_{i,t}}{\hat{\sigma}_{m,t}}$$

where $\hat{\sigma}_{i,t}, \hat{\sigma}_{m,t}$ are annualized standard deviations of 1-year daily log excess returns, and $\hat{\rho}_{i,t}$ is the correlation of 5-year overlapping 3-day log excess returns:
$$\rho^{3d}_{i,d} \;=\; \sum_{k=0}^{2} \log(1 + r^{e}_{i,\,d-k})$$
(overlapping 3-day returns mitigate nonsynchronous trading; Dimson 1979).

Apply Vasicek-type shrinkage toward 1 (Frazzini & Pedersen 2014 §3.1):
$$\hat{\beta}_{i,t} \;=\; 0.6 \cdot \hat{\beta}_{i,t}^{\text{TS}} + 0.4 \cdot 1$$

**Signal.**
$$\text{BAB}_{i,t} \;=\; -\hat{\beta}_{i,t}$$

**Parameters.** Correlation window 1250 trading days (5y), minimum 750 observations. Volatility window 252 trading days (1y), minimum 120 observations.

**Sign.** $(-)$ on raw beta; $(+)$ on the signal as defined (BAB is already sign-adjusted).

**Portfolio construction (optional).** For replicating the Frazzini–Pedersen BAB factor specifically, rank stocks by $\hat{\beta}_{i,t}$, form beta-neutral legs with weights
$$w^H_{i,t} = k \cdot (z_{i,t} - \bar{z}_t)^+, \qquad w^L_{i,t} = -k \cdot (z_{i,t} - \bar{z}_t)^-$$
where $z_{i,t}$ is the cross-sectional rank of $\hat{\beta}_{i,t}$, $\bar{z}_t$ its mean, and $k$ normalizes the legs to unit gross exposure. Deleverage the low-beta leg by $1/\beta^L$ and delever the high-beta leg by $1/\beta^H$.

**Implementation note.** The 5-year correlation window materially reduces universe coverage. Record coverage loss explicitly in backtest diagnostics; a fallback 3-year correlation window may be provided for robustness but is not the primary specification.

---

### 6. MAX

**Inputs.** `P_adj`.

**Definition.** Average of the $N$ largest daily returns in the prior month.

**Formula.**
$$\text{MAX}_{i,t}^{(N)} \;=\; \frac{1}{N} \sum_{k=1}^{N} r_{i,(k)}$$

where $r_{i,(1)} \geq r_{i,(2)} \geq \dots$ are the order statistics of $\{r_{i,d}\}_{d=t-20}^{t}$.

**Parameters.** $N = 5$ primary specification (Bali et al. 2017); $N = 1$ as the Bali–Cakici–Whitelaw (2011) original, reported as robustness. Lookback 21 trading days, minimum 15 valid observations.

**Sign.** $(-)$ — lottery-like stocks underperform.

---

### 7. Amihud Illiquidity (ILLIQ)

**Inputs.** `P_adj` (for returns), `P_raw` and `V` (for dollar volume).

**Definition.** Average daily absolute return per dollar of volume.

**Formula.**
$$\text{ILLIQ}_{i,t} \;=\; \frac{1}{D_{i,t}} \sum_{d \in W_t} \frac{|r_{i,d}|}{\text{DVOL}_{i,d}} \cdot 10^{6}$$

where $\text{DVOL}_{i,d} = P_{i,d}^{\text{raw}} \cdot V_{i,d}$ is daily dollar volume (raw price so that DVOL reflects actual dollars traded, not split-adjusted notional). $W_t$ is the lookback window and $D_{i,t}$ is the number of valid trading days in it. The $10^6$ scaling is cosmetic.

**Parameters.** Monthly signal: $W_t$ = prior 21 days, minimum 15 valid days. Annual signal (Amihud 2002 original): $W_t$ = prior 252 days, minimum 200 valid days.

**Sign.** $(+)$ — illiquid stocks earn a premium.

**Implementation note.**

- Days with zero volume are dropped before averaging, not treated as division-by-zero.
- Apply $\log(1 + \text{ILLIQ})$ before ranking or regressing, to tame the heavy right tail.
- Cross-country comparability of raw ILLIQ is poor because dollar volume scales with price level; for international use, consider the Karolyi–Lee–van Dijk (2012) scale adjustment.

---

### 8. Turnover (TURN)

**Inputs.** `V`, `S`.

**Definition.** Average daily share turnover over the prior month.

**Formula.**
$$\text{TURN}_{i,t} \;=\; \frac{1}{21} \sum_{d=t-20}^{t} \frac{V_{i,d}}{S_{i,d}}$$

**Parameters.** Lookback 21 trading days, minimum 15 valid observations.

**Sign.** $(-)$ — high-turnover stocks underperform (divergence-of-opinion; Lee & Swaminathan 2000).

**Implementation note.**

- For NASDAQ stocks pre-2004, apply the Gao–Ritter (2010) schedule to correct for double-counted dealer volume: scale volume by 0.50 (pre-2001), 0.62 (2001), 0.75 (2002), 0.82 (2003), 1.00 thereafter.
- Shares outstanding should be carried forward from the most recent change in `CA` within the month; if `S` is only available at month-end, carry forward within the month.

---

### 9. Size (SIZE)

**Inputs.** `MCap`.

**Definition.** Log firm-level market capitalization.

**Formula.**
$$\text{SIZE}_{i,t} \;=\; \log(\text{MCap}_{i,t})$$

**Parameters.** Point-in-time at formation date $t$.

**Sign.** $(-)$ — small-cap premium, weak post-1980 and largely subsumed by other factors.

**Implementation note.** Retained primarily as a control variable in multivariate regressions and as an interaction term, rather than as a standalone alpha source. Pure size sorts should be reported with and without microcap exclusion (bottom 20% NYSE breakpoint).

---

### 10. Composite Equity Issuance (CEI)

**Inputs.** `MCap`, `P_adj`.

**Definition.** Log growth in market equity over 5 years, net of the log total return, capturing net share issuance in dollar terms without requiring share-count data.

**Formula.**
$$\text{CEI}_{i,t} \;=\; \log\!\left(\frac{\text{MCap}_{i,t}}{\text{MCap}_{i,t-1260}}\right) - \rho_{i,\,t-1260 \to t}$$

where $\rho_{i,\,t-1260 \to t} = \sum_{d=t-1259}^{t} \rho_{i,d}$ is the cumulative log total return over the past 5 years.

**Parameters.** Lookback 1260 trading days (5 years), minimum 1000 valid observations.

**Sign.** $(-)$ — firms that issue equity (high CEI) underperform; firms that repurchase (negative CEI) outperform.

**Implementation note.** The level term uses vendor `MCap` and the return term uses adjusted total-return prices — each sourced cleanly from its own system. The formula is well-defined regardless of how each series is internally adjusted, provided `MCap` is point-in-time firm-level market cap and $\rho$ is the adjusted total-return cumulative log return. This is a meaningful simplification over reconstructing market cap from $P \cdot S$.

---

### 11. Overnight Return (ON)

**Inputs.** `OHLC_raw`, `CA`.

**Definition.** Average close-to-open return over the prior month, net of overnight corporate actions. Lou, Polk & Skouras (2019) show the overnight component of the daily total return is persistent at the firm level and cross-sectionally predictive.

**Formula.** Daily overnight return using raw prices and the corporate actions table:
$$r^O_{i,d} \;=\; \frac{O_{i,d}^{\text{raw}}}{P_{i,d-1}^{\text{raw}} \cdot (1 + f_{i,d})} - 1$$

where $f_{i,d}$ is the combined split/dividend adjustment factor for actions with ex-date $d$ (zero on non-event days; obtained from `CA`). The complementary intraday return is $r^I_{i,d} = P_{i,d}^{\text{raw}}/O_{i,d}^{\text{raw}} - 1$, and the two satisfy $(1 + r^O)(1 + r^I) = 1 + r_{i,d}$ by the reconciliation identity in §1.1.

Signal:
$$\text{ON}_{i,t} \;=\; \frac{1}{21} \sum_{d=t-20}^{t} r^O_{i,d}$$

**Parameters.** Lookback 21 trading days, minimum 15 valid observations.

**Sign.** $(+)$ — high past overnight returns predict higher future returns.

**Implementation note.** This is the only signal in the Tier 1 set that requires the corporate actions table directly (BAB, CEI, and others use it indirectly via the price-system reconciliation). If `CA` is incomplete, this signal must be gated or excluded — do not fall back to adjusted prices, which would systematically distort overnight returns on ex-dividend days.

---

### 12. Same-Month Seasonality (SEAS)

**Inputs.** `P_adj`.

**Definition.** Average return in the same calendar month over the prior $K$ years (Heston & Sadka 2008).

**Formula.** Let $r_{i,m,y}$ denote the return of stock $i$ in calendar month $m$ of year $y$, and let $t$ fall in month $m_t$ and year $y_t$:
$$\text{SEAS}_{i,t} \;=\; \frac{1}{K_{i,t}} \sum_{\substack{k=1 \\ r_{i,m_t,y_t-k}\,\text{valid}}}^{K} r_{i,\,m_t,\,y_t - k}$$

where $K_{i,t}$ is the number of valid same-month observations in the $K$-year window.

**Parameters.** $K = 10$ years (Heston–Sadka baseline). Minimum $K_{i,t} \geq 5$. Robustness at $K = 20$.

**Sign.** $(+)$ — same-month historical returns predict future same-month returns.

**Implementation note.**

- The signal is naturally exposed to survivorship bias in older firms. Point-in-time universe construction (§1.4) mitigates but does not eliminate this: firms with 10 years of history are systematically different from firms without, and interpretation should account for the selection.
- Heston–Sadka report that their effect survives orthogonalization against 12-1 momentum. In multi-factor tests, orthogonalize explicitly — the raw signal is mildly correlated with MOM_12_1 because recent same-calendar-month returns appear in both.

---

## 5. Constructed Inputs

### 5.1 Market return $r_{m,d}$

Daily cap-weighted return of the signal universe:
$$r_{m,d} \;=\; \frac{\sum_i \text{MCap}_{i,d-1} \cdot r_{i,d}}{\sum_i \text{MCap}_{i,d-1}}$$

Weights use $\text{MCap}_{i,d-1}$ to avoid look-ahead. Exclude stocks flagged as delisted with ex-date $\leq d$ from the sum.

### 5.2 Risk-free rate $r_{f,d}$

External Treasury-bill series if available; otherwise $r_{f,d} = 0$. This is innocuous for cross-sectionally standardized signals (IVOL, BAB) because $r_{f,d}$ is cross-sectionally constant on each date.

### 5.3 Internal SMB factor (optional)

$$\text{SMB}_d \;=\; \bar{r}_{d,\text{small}} - \bar{r}_{d,\text{large}}$$

using the NYSE median of $\text{MCap}_{i,t}$ as the size cut (if exchange data is available; otherwise full-sample median).

### 5.4 Universe snapshot $U_t$

Set of eligible tickers at formation date $t$, constructed from `CA`, exchange flags, and share-class identifiers per §1.4.

---

## 6. Output Contract

Each signal module exposes:

```python
from typing import Literal, FrozenSet
from dataclasses import dataclass


@dataclass(frozen=True)
class SignalSpec:
    name: str
    native_frequency: Literal["D", "W", "M"]
    lookback_days: int
    skip_days: int
    sign: Literal[+1, -1]
    min_obs: int
    inputs: FrozenSet[str]  # subset of {"P_adj", "OHLC_adj", "P_raw",
                            #            "OHLC_raw", "V", "S", "MCap",
                            #            "r_m", "r_f", "CA"}
    reference: str  # BibTeX-style citation key


def compute(panel: Panel, asof: Date, cal: Calendar | None = None) -> Series:
    """
    Compute cross-sectional raw signal values as of `asof`.

    Returns
    -------
    Series indexed by ticker, dtype float.

    Contract
    --------
    - Output is the raw signal value (not ranked, not winsorized).
      Ranking and standardization happen in the consumer layer.
    - Higher raw values correspond to higher expected future return
      after multiplication by SPEC.sign.
    - Tickers with any missing required input over the lookback window,
      or fewer than SPEC.min_obs valid observations, return NaN.
      The signal layer does not impute; the consumer decides the
      missing-data policy.
    - Ties in the signal value are permitted; deterministic
      tie-breaking happens at the ranking layer, not here.
    - The function is deterministic: identical inputs produce identical
      outputs regardless of machine, thread count, or library version.
    - `cal` is used only for calendar-aware windowing (e.g., mapping
      "21 trading days" to actual dates). Defaults to the backtest
      layer's calendar if None.
    """
```

### Missing-data policy

A single rule, applied uniformly: if a ticker lacks any required input over the declared lookback window, or has fewer than `min_obs` valid daily observations, the signal returns NaN for that ticker. The signal layer never imputes, forward-fills, or extrapolates. Consumers (the portfolio layer, the evaluation layer) decide what to do with NaN — drop, carry forward the previous signal, or impute with the cross-sectional median — and that choice is logged per backtest.

### Determinism

Signal implementations must be deterministic. Random tie-breaking, hash-ordering dependencies, and non-stable sorts are forbidden. Sort order for any intermediate operation must be explicit and stable.

---

## 7. Open Questions / Decisions to Record Per Backtest

- **Price filter threshold.** $5 is US-standard but arbitrary in other markets; record explicitly.
- **NASDAQ volume adjustment.** Gao–Ritter schedule applied by default; flag if skipped.
- **Delisting return proxy.** Default $-30\%$ for performance-related delistings, $0\%$ otherwise, when `CA` lacks explicit values; record the default used.
- **Share-class vs. firm-level MCap.** Prefer firm-level; if only share-class data is available, document the aggregation method.
- **Currency and cross-listing.** Scope is US equities unless explicitly extended; cross-listings introduce duplicate tickers that must be resolved in $U_t$.
- **Corporate-action table coverage.** The ON signal, in particular, is gated on reliable `CA` coverage back through the full backtest sample.
