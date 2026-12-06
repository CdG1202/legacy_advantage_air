"""The Legacy Advantage Air integration, for MyAir3 (iZS10.3) controllers."""

from __future__ import annotations

from homeassistant.const import CONF_HOST, CONF_PASSWORD, CONF_PORT, Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.device_registry import format_mac

from .api import LegacyAdvantageAirApi
from .const import DOMAIN
from .coordinator import LegacyAdvantageAirConfigEntry, LegacyAdvantageAirCoordinator

PLATFORMS = [Platform.CLIMATE, Platform.FAN]

LEGACY_TITLE = "Legacy Advantage Air"


async def async_setup_entry(hass: HomeAssistant, entry: LegacyAdvantageAirConfigEntry) -> bool:
    """Connect to a controller and set up its entities."""
    api = LegacyAdvantageAirApi(
        async_get_clientsession(hass),
        entry.data[CONF_HOST],
        entry.data[CONF_PORT],
        entry.data[CONF_PASSWORD],
    )
    coordinator = LegacyAdvantageAirCoordinator(hass, entry, api)
    await coordinator.async_config_entry_first_refresh()

    _async_migrate_entry(hass, entry, coordinator.data.mac)

    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_async_reload_on_update))
    return True


async def async_unload_entry(hass: HomeAssistant, entry: LegacyAdvantageAirConfigEntry) -> bool:
    """Unload a controller."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def _async_reload_on_update(
    hass: HomeAssistant, entry: LegacyAdvantageAirConfigEntry
) -> None:
    await hass.config_entries.async_reload(entry.entry_id)


def _async_migrate_entry(
    hass: HomeAssistant, entry: LegacyAdvantageAirConfigEntry, mac: str
) -> None:
    """Bring entries created by the earlier private version up to date."""
    updates: dict[str, str] = {}
    if entry.title == LEGACY_TITLE:
        updates["title"] = f"Advantage Air {entry.data[CONF_HOST]}"
    if entry.unique_id is None and mac:
        unique_id = format_mac(mac)
        if not any(
            other.unique_id == unique_id for other in hass.config_entries.async_entries(DOMAIN)
        ):
            updates["unique_id"] = unique_id
    if updates:
        hass.config_entries.async_update_entry(entry, **updates)

    # The earlier private version created a per-zone binary sensor duplicating the fan's state.
    registry = er.async_get(hass)
    for registry_entry in er.async_entries_for_config_entry(registry, entry.entry_id):
        if registry_entry.domain == Platform.BINARY_SENSOR:
            registry.async_remove(registry_entry.entity_id)
