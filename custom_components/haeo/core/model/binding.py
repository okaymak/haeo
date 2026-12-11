"""Tell what a binding shadow price says about a plan.

A shadow price is zero when its constraint is slack and non-zero when it binds,
so a non-zero one splits a decision into "a limit stopped it" and "nothing was in
the way, so it was economic". The output's name says which kind of limit it is.
"""

from enum import StrEnum
from typing import Final

BINDING_TOLERANCE: Final = 1e-6
"""Smallest shadow price, in currency per kWh, that counts as a binding constraint."""


class BindingKind(StrEnum):
    """What a binding shadow price says about the plan."""

    CAPACITY = "capacity"
    """A power or state of charge limit was reached, so the plan was forced there."""
    FORECAST = "forecast"
    """A forecast limit, which binds by construction: load must be met and generation cannot exceed its forecast."""
    BALANCE = "balance"
    """The value of energy at a point, non-zero almost everywhere, so it explains economics rather than a limit."""


# Name parts of the shadow price outputs that are not capacity limits
_KIND_MARKERS: Final = (("_power_balance", BindingKind.BALANCE), ("_forecast_limit", BindingKind.FORECAST))


def binding_kind(output_name: str) -> BindingKind:
    """Return what a shadow price output says about the plan when it binds, by its name."""
    return next((kind for marker, kind in _KIND_MARKERS if marker in output_name), BindingKind.CAPACITY)


def binds(shadow_price: float, tolerance: float = BINDING_TOLERANCE) -> bool:
    """Return whether a shadow price is large enough to count as its constraint binding."""
    return abs(shadow_price) > tolerance


__all__ = ["BINDING_TOLERANCE", "BindingKind", "binding_kind", "binds"]
