"""Report which constraints were binding, and when.

This is the first question to ask about any optimizer decision: was it forced or
chosen? A shadow price is zero when its constraint is slack and non-zero when it
binds, so scanning the duals splits the plan into "a limit stopped it" — naming
which limit — and "nothing was in the way, so it was economic".
"""

from collections.abc import Mapping, Sequence
from typing import Final

from custom_components.haeo.core.model.binding import BINDING_TOLERANCE, BindingKind, binding_kind, binds

from .series import forecast_series

NAME: Final = "binding"
HELP: Final = "Which constraints bind, and when (arg: tolerance in $/kWh, default 1e-6)"

SHADOW_SUFFIX: Final = "_shadow_price"
MAX_INTERVALS_SHOWN: Final = 6


def _summarize(times: Sequence[str]) -> str:
    if len(times) <= MAX_INTERVALS_SHOWN:
        return ", ".join(times)
    shown = ", ".join(times[:MAX_INTERVALS_SHOWN])
    return f"{shown}, +{len(times) - MAX_INTERVALS_SHOWN} more"


def run(outputs: Mapping[str, object], config: Mapping[str, object], argument: str) -> str:  # noqa: ARG001 (config unused; the analysis interface is uniform across modules)
    """Return a summary of which constraints bind over the horizon."""
    try:
        tolerance = float(argument) if argument else BINDING_TOLERANCE
    except ValueError:
        return f"binding: tolerance must be a number, got {argument!r}"

    # A negative tolerance passes every dual, including exact zeros, which would
    # report slack constraints as forced decisions.
    if tolerance < 0:
        return f"binding: tolerance must not be negative, got {tolerance:g}"

    shadow_ids = sorted(entity_id for entity_id in outputs if entity_id.endswith(SHADOW_SUFFIX))
    if not shadow_ids:
        return "binding: the export contains no shadow-price entities"

    binding_by_category: dict[BindingKind, list[str]] = {kind: [] for kind in BindingKind}
    slack: list[str] = []

    for entity_id in shadow_ids:
        points = forecast_series(outputs[entity_id])
        active = {time: value for time, value in points.items() if binds(value, tolerance)}
        label = entity_id.removeprefix("sensor.").removesuffix(SHADOW_SUFFIX)

        if not active:
            slack.append(label)
            continue

        times = sorted(active)
        low, high = min(active.values()), max(active.values())
        span = f"{low:.4f}" if low == high else f"{low:.4f} to {high:.4f}"
        entry = f"  {label}\n      {len(active)}/{len(points)} intervals, {span} $/kWh\n      {_summarize(times)}"
        binding_by_category[binding_kind(entity_id)].append(entry)

    lines = [f"Binding constraints (|dual| > {tolerance:g} $/kWh)", ""]

    if binding_by_category[BindingKind.CAPACITY]:
        lines += [
            "CAPACITY LIMITS REACHED — the optimizer was forced here:",
            *binding_by_category[BindingKind.CAPACITY],
            "",
        ]
    else:
        lines += [
            "CAPACITY LIMITS REACHED — none.",
            "  No power or state-of-charge limit binds anywhere in the horizon, so nothing",
            "  physical constrained the plan. Every decision was economic; explain it as a",
            "  price comparison rather than as a limit.",
            "",
        ]

    if binding_by_category[BindingKind.FORECAST]:
        lines += [
            "FORECAST LIMITS — bind by construction, so this is expected:",
            "  The dual is what an extra kWh of that resource would have been worth,",
            "  not evidence the optimizer was denied a choice.",
            *binding_by_category[BindingKind.FORECAST],
            "",
        ]

    if binding_by_category[BindingKind.BALANCE]:
        lines += [
            "MARGINAL ENERGY VALUE — what power is worth at each point:",
            *binding_by_category[BindingKind.BALANCE],
            "",
        ]

    if slack:
        lines += ["SLACK THROUGHOUT — never limited the plan:", "  " + ", ".join(slack), ""]

    lines += [
        "Note: not every limit publishes a dual. Where a flow sits exactly at its",
        "configured maximum but no dual appears here, check the limit directly.",
    ]
    return "\n".join(lines)
