# Two-price-system reconciliation identity. See signals_spec.md §1.1.

from __future__ import annotations

from signals.data.reconcile import reconcile_identity


def test_identity_holds_on_synthetic_panel(synthetic_panel) -> None:  # type: ignore[no-untyped-def]
    violations = reconcile_identity(
        synthetic_panel.prices_adj,
        synthetic_panel.prices_raw,
        synthetic_panel.corp_actions_table,
    )
    assert violations.height == 0
