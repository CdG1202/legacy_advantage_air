"""Diagnostics download for Legacy Advantage Air."""

from __future__ import annotations

from dataclasses import asdict
from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.const import CONF_PASSWORD
from homeassistant.core import HomeAssistant

from .coordinator import LegacyAdvantageAirConfigEntry

TO_REDACT = {CONF_PASSWORD, "mac", "unique_id"}


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: LegacyAdvantageAirConfigEntry
) -> dict[str, Any]:
    """Return the entry and the last state read from the controller."""
    state = entry.runtime_data.data
    system = asdict(state)
    system["constant_zones"] = list(state.constant_zones)
    system["zones"] = {str(number): asdict(zone) for number, zone in state.zones.items()}
    return {
        "entry": async_redact_data(entry.as_dict(), TO_REDACT),
        "system": async_redact_data(system, TO_REDACT),
    }
