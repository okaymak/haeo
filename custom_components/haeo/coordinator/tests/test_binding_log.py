"""Tests for the debug log line naming the limits that bind in a plan's first period."""

import logging

# Coordinator output fixtures use runtime string keys that cannot satisfy the
# Literal key types of SubentryDevices.
from typing import Any  # noqa: TID251
from unittest.mock import patch

from homeassistant.core import HomeAssistant
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.haeo.coordinator import CoordinatorOutput, HaeoDataUpdateCoordinator, first_period_binding
from custom_components.haeo.coordinator.tests.helpers import network_double
from custom_components.haeo.core.model import OutputType

PRICE_UNIT = "€/kWh"


def shadow_price(first_period: float) -> CoordinatorOutput:
    """Return a shadow price output whose first period has the given value."""
    return CoordinatorOutput(type=OutputType.SHADOW_PRICE, unit=PRICE_UNIT, state=first_period, forecast=None)


def power(first_period: float) -> CoordinatorOutput:
    """Return a power output whose first period has the given value."""
    return CoordinatorOutput(type=OutputType.POWER, unit="kW", state=first_period, forecast=None)


@pytest.mark.parametrize(
    ("outputs", "expected"),
    [
        pytest.param(
            {"Battery": {"battery": {"battery_soc_max": shadow_price(0.0312)}}},
            "limits Battery battery_soc_max 0.0312 €/kWh",
            id="capacity_limit",
        ),
        pytest.param(
            {
                "Battery": {
                    "battery": {"battery_soc_max": shadow_price(0.0), "battery_power_balance": shadow_price(0.3)}
                },
                "Grid": {"grid": {"grid_power_max_import_price": shadow_price(1e-9), "grid_power": power(5.0)}},
            },
            "no limits, an economic choice",
            id="slack_balance_and_other_outputs_left_out",
        ),
        pytest.param(
            {"Solar South": {"solar": {"solar_forecast_limit": shadow_price(-0.241)}}},
            "no limits, an economic choice; forecasts Solar South solar_forecast_limit -0.2410 €/kWh",
            id="forecast_limit_only",
        ),
        pytest.param(
            {
                "Battery": {"battery": {"battery_soc_max": shadow_price(0.0312)}},
                "Grid": {"grid": {"grid_power_max_import_price": shadow_price(0.005)}},
                "Solar South": {"solar": {"solar_forecast_limit": shadow_price(0.241)}},
            },
            "limits Battery battery_soc_max 0.0312 €/kWh, Grid grid_power_max_import_price 0.0050 €/kWh; "
            "forecasts Solar South solar_forecast_limit 0.2410 €/kWh",
            id="limits_and_forecasts",
        ),
    ],
)
def test_first_period_binding_names_the_binding_limits(outputs: dict[str, Any], expected: str) -> None:
    """Binding capacity and forecast limits are named with their first period's price; the rest is left out."""
    assert first_period_binding(outputs) == expected


@pytest.mark.usefixtures("mock_runtime_data")
async def test_optimization_logs_the_first_period_binding_at_debug(
    hass: HomeAssistant,
    mock_hub_entry: MockConfigEntry,
    caplog: pytest.LogCaptureFixture,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Each optimization logs which limits bind in its first period when debug logging is on."""
    # HAEO's loggers write to the console only, so let this one reach caplog
    monkeypatch.setattr(logging.getLogger("custom_components.haeo"), "propagate", True)
    caplog.set_level(logging.DEBUG, logger="custom_components.haeo.coordinator")
    coordinator = HaeoDataUpdateCoordinator(hass, mock_hub_entry)
    network = network_double()
    coordinator._network = network
    network.optimize.return_value = 1.0
    network.elements = {}
    network.relaxations = ()

    with patch.object(coordinator, "loaded_configs", return_value={}):
        await coordinator._async_update_data()

    assert "First period binding: no limits, an economic choice" in caplog.text
