"""Polls a MyAir3 controller."""

from __future__ import annotations

from datetime import timedelta
import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import LegacyAdvantageAirApi, LegacyAdvantageAirError, SystemState
from .const import CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL, DOMAIN

_LOGGER = logging.getLogger(__name__)

type LegacyAdvantageAirConfigEntry = ConfigEntry[LegacyAdvantageAirCoordinator]


class LegacyAdvantageAirCoordinator(DataUpdateCoordinator[SystemState]):
    """Fetches system and zone state on a fixed interval."""

    config_entry: LegacyAdvantageAirConfigEntry

    def __init__(
        self,
        hass: HomeAssistant,
        entry: LegacyAdvantageAirConfigEntry,
        api: LegacyAdvantageAirApi,
    ) -> None:
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=f"{DOMAIN} {entry.data[CONF_HOST]}",
            update_interval=timedelta(
                seconds=int(entry.options.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL))
            ),
        )
        self.api = api

    async def _async_update_data(self) -> SystemState:
        try:
            return await self.api.async_get_state()
        except LegacyAdvantageAirError as err:
            raise UpdateFailed(str(err)) from err
