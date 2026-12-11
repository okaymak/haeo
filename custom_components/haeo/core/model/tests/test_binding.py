"""Tests for telling what a binding shadow price says about a plan."""

import pytest

from custom_components.haeo.core.model.binding import BINDING_TOLERANCE, BindingKind, binding_kind, binds


@pytest.mark.parametrize(
    ("output_name", "kind"),
    [
        ("battery_soc_max", BindingKind.CAPACITY),
        ("grid_power_max_import_price", BindingKind.CAPACITY),
        ("solar_forecast_limit", BindingKind.FORECAST),
        ("load_forecast_limit_price", BindingKind.FORECAST),
        ("battery_power_balance", BindingKind.BALANCE),
        ("inverter_dc_bus_power_balance", BindingKind.BALANCE),
        ("sensor.battery_soc_max_shadow_price", BindingKind.CAPACITY),
    ],
)
def test_binding_kind_follows_the_output_name(output_name: str, kind: BindingKind) -> None:
    """Balance and forecast limits are recognized by name, and every other shadow price is a capacity limit."""
    assert binding_kind(output_name) is kind


@pytest.mark.parametrize(
    ("shadow_price", "tolerance", "expected"),
    [
        (0.0, BINDING_TOLERANCE, False),
        (BINDING_TOLERANCE, BINDING_TOLERANCE, False),
        (2 * BINDING_TOLERANCE, BINDING_TOLERANCE, True),
        (-0.03, BINDING_TOLERANCE, True),
        (0.03, 0.05, False),
    ],
)
def test_binds_compares_the_size_with_the_tolerance(shadow_price: float, tolerance: float, *, expected: bool) -> None:
    """A shadow price binds when its size, positive or negative, is above the tolerance."""
    assert binds(shadow_price, tolerance) is expected
