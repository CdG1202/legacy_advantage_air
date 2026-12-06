"""Climate entity for the air conditioner itself."""

from __future__ import annotations

from typing import Any

from homeassistant.components.climate import (
    ATTR_HVAC_MODE,
    FAN_HIGH,
    FAN_LOW,
    FAN_MEDIUM,
    ClimateEntity,
    ClimateEntityFeature,
    HVACMode,
)
from homeassistant.const import ATTR_TEMPERATURE, UnitOfTemperature
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import LegacyAdvantageAirConfigEntry, LegacyAdvantageAirCoordinator
from .entity import LegacyAdvantageAirEntity

PARALLEL_UPDATES = 0

HVAC_MODE_TO_DEVICE = {HVACMode.COOL: 1, HVACMode.HEAT: 2, HVACMode.FAN_ONLY: 3}
DEVICE_TO_HVAC_MODE = {value: key for key, value in HVAC_MODE_TO_DEVICE.items()}

FAN_MODE_TO_DEVICE = {FAN_LOW: 1, FAN_MEDIUM: 2, FAN_HIGH: 3}
DEVICE_TO_FAN_MODE = {value: key for key, value in FAN_MODE_TO_DEVICE.items()}


async def async_setup_entry(
    hass: HomeAssistant,
    entry: LegacyAdvantageAirConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add the climate entity for a controller."""
    async_add_entities([LegacyAdvantageAirClimate(entry.runtime_data)])


class LegacyAdvantageAirClimate(LegacyAdvantageAirEntity, ClimateEntity):
    """The air conditioner: power, mode, fan speed and target temperature."""

    _attr_name = None
    _attr_hvac_modes = [HVACMode.OFF, *HVAC_MODE_TO_DEVICE]
    _attr_fan_modes = list(FAN_MODE_TO_DEVICE)
    _attr_supported_features = (
        ClimateEntityFeature.TARGET_TEMPERATURE
        | ClimateEntityFeature.FAN_MODE
        | ClimateEntityFeature.TURN_ON
        | ClimateEntityFeature.TURN_OFF
    )
    _attr_native_temperature_unit = UnitOfTemperature.CELSIUS
    _attr_min_temp = 16
    _attr_max_temp = 32
    _attr_target_temperature_step = 1

    def __init__(self, coordinator: LegacyAdvantageAirCoordinator) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.config_entry.entry_id}_climate"

    @property
    def native_current_temperature(self) -> float | None:
        """Return the temperature measured at the controller."""
        return self.coordinator.data.actual_temp

    @property
    def native_target_temperature(self) -> float | None:
        """Return the target temperature."""
        return self.coordinator.data.desired_temp

    @property
    def hvac_mode(self) -> HVACMode | None:
        """Return the current mode, or off."""
        if not self.coordinator.data.aircon_on:
            return HVACMode.OFF
        return DEVICE_TO_HVAC_MODE.get(self.coordinator.data.mode)

    @property
    def fan_mode(self) -> str | None:
        """Return the fan speed."""
        return DEVICE_TO_FAN_MODE.get(self.coordinator.data.fan_speed)

    async def async_set_temperature(self, **kwargs: Any) -> None:
        """Set the target temperature, and the mode if one was given."""
        values = {"centralDesiredTemp": round(kwargs[ATTR_TEMPERATURE])}
        if (hvac_mode := kwargs.get(ATTR_HVAC_MODE)) is not None:
            values |= self._hvac_mode_values(hvac_mode)
        await self._async_command(self.coordinator.api.async_set_system(values))

    async def async_set_hvac_mode(self, hvac_mode: HVACMode) -> None:
        """Turn off, or turn on in the given mode."""
        await self._async_command(
            self.coordinator.api.async_set_system(self._hvac_mode_values(hvac_mode))
        )

    async def async_set_fan_mode(self, fan_mode: str) -> None:
        """Set the fan speed."""
        await self._async_command(
            self.coordinator.api.async_set_system({"fanSpeed": FAN_MODE_TO_DEVICE[fan_mode]})
        )

    async def async_turn_on(self) -> None:
        """Turn on in the last used mode."""
        await self._async_command(self.coordinator.api.async_set_system({"airconOnOff": 1}))

    async def async_turn_off(self) -> None:
        """Turn off."""
        await self._async_command(self.coordinator.api.async_set_system({"airconOnOff": 0}))

    @staticmethod
    def _hvac_mode_values(hvac_mode: HVACMode) -> dict[str, int]:
        if hvac_mode == HVACMode.OFF:
            return {"airconOnOff": 0}
        return {"airconOnOff": 1, "mode": HVAC_MODE_TO_DEVICE[hvac_mode]}
