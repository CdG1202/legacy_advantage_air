"""Base entity for Legacy Advantage Air."""

from __future__ import annotations

from collections.abc import Awaitable

from homeassistant.const import CONF_HOST, CONF_PORT
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.device_registry import CONNECTION_NETWORK_MAC, DeviceInfo, format_mac
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .api import LegacyAdvantageAirError
from .const import DOMAIN
from .coordinator import LegacyAdvantageAirCoordinator


class LegacyAdvantageAirEntity(CoordinatorEntity[LegacyAdvantageAirCoordinator]):
    """An entity belonging to one controller."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: LegacyAdvantageAirCoordinator) -> None:
        super().__init__(coordinator)
        entry = coordinator.config_entry
        mac = coordinator.data.mac
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            connections={(CONNECTION_NETWORK_MAC, format_mac(mac))} if mac else set(),
            manufacturer="Advantage Air",
            model="MyAir3 (iZS10.3)",
            name=f"Advantage Air {entry.data[CONF_HOST]}",
            configuration_url=f"http://{entry.data[CONF_HOST]}:{entry.data[CONF_PORT]}",
        )

    async def _async_command(self, command: Awaitable[None]) -> None:
        """Send a command, then refresh so the result shows straight away."""
        try:
            await command
        except LegacyAdvantageAirError as err:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="command_failed",
                translation_placeholders={"error": str(err)},
            ) from err
        await self.coordinator.async_request_refresh()
