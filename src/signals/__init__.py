# Package root: flat registry mapping signal name → module.

from __future__ import annotations

from types import ModuleType

from signals.core import Panel, SignalSpec
from signals.signals import (
    bab,
    cei,
    fifty_two_high,
    illiq,
    ivol,
    max_ret,
    mom_12_1,
    overnight,
    reversal,
    seasonality,
    size,
    turnover,
)

REGISTRY: dict[str, ModuleType] = {
    mom_12_1.SPEC.name: mom_12_1,
    reversal.SPEC.name: reversal,
    fifty_two_high.SPEC.name: fifty_two_high,
    ivol.SPEC.name: ivol,
    bab.SPEC.name: bab,
    max_ret.SPEC.name: max_ret,
    illiq.SPEC.name: illiq,
    turnover.SPEC.name: turnover,
    size.SPEC.name: size,
    cei.SPEC.name: cei,
    overnight.SPEC.name: overnight,
    seasonality.SPEC.name: seasonality,
}

__all__ = ["Panel", "SignalSpec", "REGISTRY"]
