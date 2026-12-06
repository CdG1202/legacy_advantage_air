"""Fan entities for zones: on/off plus how far each zone's damper is open."""

from __future__ import annotations

from typing import Any

from homeassistant.components.fan import FanEntity, FanEntityFeature
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .api import Zone
from .const import DOMAIN
from .coordinator import LegacyAdvantageAirConfigEntry, LegacyAdvantageAirCoordinator
from .entity import LegacyAdvantageAirEntity

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: LegacyAdvantageAirConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add a fan entity for each zone the controller reports."""
    coordinator = entry.runtime_data
    async_add_entities(
        LegacyAdvantageAirZone(coordinator, number) for number in coordinator.data.zones
    )


def _snap(percentage: int) -> int:
    """Round to the controller's 10% steps, between 10 and 100."""
    return min(100, max(10, round(percentage / 10) * 10))


class LegacyAdvantageAirZone(LegacyAdvantageAirEntity, FanEntity):
    """A zone. Percentage is how far the zone's damper is open."""

    _attr_translation_key = "zone"
    _attr_speed_count = 10

    def __init__(self, coordinator: LegacyAdvantageAirCoordinator, number: int) -> None:
        super().__init__(coordinator)
        self._number = number
        self._constant = number in coordinator.data.constant_zones
        self._attr_unique_id = f"{coordinator.config_entry.entry_id}_zone_{number}_fan"
        self._zone_name = zone_name = coordinator.data.zones[number].name.title()
        self._attr_extra_state_attributes = {"constant_zone": self._constant}
        self._attr_supported_features = FanEntityFeature.SET_SPEED | FanEntityFeature.TURN_ON
        if self._constant:
            # Named through translations so it reads "<zone> (constant)".
            self._attr_translation_key = "constant_zone"
            self._attr_translation_placeholders = {"zone_name": zone_name}
        else:
            self._attr_name = zone_name
            self._attr_supported_features |= FanEntityFeature.TURN_OFF

    @property
    def _zone(self) -> Zone | None:
        return self.coordinator.data.zones.get(self._number)

    @property
    def available(self) -> bool:
        """Return whether the zone was in the last update."""
        return super().available and self._zone is not None

    @property
    def is_on(self) -> bool:
        """A zone counts as on when the aircon is on and the zone is open."""
        zone = self._zone
        return bool(zone and zone.is_open and self.coordinator.data.aircon_on)

    @property
    def percentage(self) -> int:
        """Return how far the zone is open, or 0 when it's off."""
        zone = self._zone
        return zone.percent if zone and self.is_on else 0

    async def async_set_percentage(self, percentage: int) -> None:
        """Set how far the zone is open. 0 turns it off."""
        if percentage == 0:
            await self.async_turn_off()
            return
        self._check_aircon_on()
        await self._async_command(
            self.coordinator.api.async_open_zone(self._number, _snap(percentage))
        )

    async def async_turn_on(
        self,
        percentage: int | None = None,
        preset_mode: str | None = None,
        **kwargs: Any,
    ) -> None:
        """Open the zone, at its last percentage unless one is given."""
        self._check_aircon_on()
        if percentage is not None:
            percent = _snap(percentage)
        else:
            zone = self._zone
            percent = zone.percent if zone and zone.percent > 0 else 100
        await self._async_command(self.coordinator.api.async_open_zone(self._number, percent))

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Close the zone."""
        if self._constant:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="constant_zone",
                translation_placeholders={"zone": self._zone_name},
            )
        self._check_aircon_on()
        await self._async_command(self.coordinator.api.async_close_zone(self._number))

    def _check_aircon_on(self) -> None:
        if not self.coordinator.data.aircon_on:
            raise ServiceValidationError(translation_domain=DOMAIN, translation_key="aircon_off")
