# Two-price-system reconciliation test. See signals_spec.md §1.1.

from __future__ import annotations

import polars as pl


def reconcile_identity(
    prices_adj: pl.DataFrame,
    prices_raw: pl.DataFrame,
    corp_actions: pl.DataFrame,
    *,
    tol: float = 1e-6,
) -> pl.DataFrame:
    """Verify (1 + r_adj) == (O_raw / (P_raw_prev * (1 + f))) * (P_raw / O_raw).

    Returns a frame of rows that violate the identity beyond `tol`.
    An empty result means the two price systems reconcile.
    """
    adj = prices_adj.select("date", "ticker", pl.col("close").alias("p_adj"))
    raw = prices_raw.select(
        "date",
        "ticker",
        pl.col("open").alias("o_raw"),
        pl.col("close").alias("p_raw"),
    )

    df = adj.join(raw, on=["date", "ticker"]).sort(["ticker", "date"])
    df = df.with_columns(
        [
            (pl.col("p_adj") / pl.col("p_adj").shift(1).over("ticker") - 1).alias("r_adj"),
            pl.col("p_raw").shift(1).over("ticker").alias("p_raw_prev"),
        ]
    )

    ca = corp_actions.select(
        pl.col("ticker"),
        pl.col("ex_date").alias("date"),
        pl.col("factor").alias("f"),
    )
    df = df.join(ca, on=["ticker", "date"], how="left").with_columns(
        pl.col("f").fill_null(0.0)
    )

    lhs = pl.col("r_adj") + 1
    rhs = (pl.col("o_raw") / (pl.col("p_raw_prev") * (1 + pl.col("f")))) * (
        pl.col("p_raw") / pl.col("o_raw")
    )
    diff = (lhs - rhs).abs()

    return df.with_columns(diff.alias("residual")).filter(
        pl.col("residual") > tol
    ).drop_nulls(subset=["residual"])
