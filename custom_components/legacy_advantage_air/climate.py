"""Climate platform for Legacy Advantage Air."""
import logging
from homeassistant.components.climate import ClimateEntity, ClimateEntityFeature
from homeassistant.components.climate.const import HVACMode
from homeassistant.const import UnitOfTemperature, ATTR_TEMPERATURE
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)
_LOGGER.setLevel(logging.INFO)  # or logging.WARNING

FAN_MODES = ["low", "medium", "high"]
HVAC_MODES = [HVACMode.OFF, HVACMode.HEAT, HVACMode.COOL, HVACMode.FAN_ONLY]

async def async_setup_entry(hass, entry, async_add_entities):
    """Set up climate platform."""
    _LOGGER.debug("Setting up climate platform for Legacy Advantage Air entry %s", entry.entry_id)
    try:
        coordinator = hass.data[DOMAIN][entry.entry_id]["coordinator"]
        api_call = hass.data[DOMAIN][entry.entry_id]["api_call"]
        # Use the IP address as a system identifier for the entity_id
        system_id = entry.data["host"].replace(".", "_")
        async_add_entities([LegacyAdvantageAirClimate(coordinator, api_call, entry, system_id)])
        _LOGGER.debug("Added climate entity for system %s", system_id)
    except Exception as e:
        _LOGGER.error("Failed to set up climate platform for entry %s: %s", entry.entry_id, str(e))
        raise

class LegacyAdvantageAirClimate(CoordinatorEntity, ClimateEntity):
    """Representation of a Legacy Advantage Air climate entity."""
    _attr_supported_features = (
        ClimateEntityFeature.TARGET_TEMPERATURE
        | ClimateEntityFeature.FAN_MODE
        | ClimateEntityFeature.TURN_OFF
        | ClimateEntityFeature.TURN_ON
    )
    _attr_native_temperature_unit = UnitOfTemperature.CELSIUS
    _attr_fan_modes = FAN_MODES
    _attr_hvac_modes = HVAC_MODES
    _attr_min_temp = 16
    _attr_max_temp = 32
    _attr_target_temperature_step = 1

    def __init__(self, coordinator, api_call, entry, system_id):
        """Initialize the climate entity."""
        super().__init__(coordinator)
        self._coordinator = coordinator
        self._api_call = api_call
        self._system_id = system_id
        self._attr_unique_id = f"{entry.entry_id}_climate"
        self._attr_entity_id = f"climate.legacy_advantage_air_{system_id}_climate"
        self._attr_name = f"Advantage Air {system_id} Climate"
        _LOGGER.debug("Initialized climate entity with unique_id: %s, entity_id: %s, name: %s", self._attr_unique_id, self._attr_entity_id, self._attr_name)

    @property
    def available(self):
        """Return if the entity is available."""
        available = self._coordinator.last_update_success
        _LOGGER.debug("Climate availability: %s", available)
        return available

    @property
    def native_current_temperature(self):
        """Return the current temperature."""
        temp = self._coordinator.data.get("centralActualTemp", 25.0)
        _LOGGER.debug("Current temperature: %s", temp)
        return temp

    @property
    def native_target_temperature(self):
        """Return the target temperature."""
        temp = self._coordinator.data.get("centralDesiredTemp", 25.0)
        _LOGGER.debug("Target temperature: %s", temp)
        return temp

    @property
    def hvac_mode(self):
        """Return the current HVAC mode."""
        _LOGGER.debug("Climate entity update - coordinator data: %s", self._coordinator.data)
        aircon_on = self._coordinator.data.get("airconOnOff", 0)
        _LOGGER.debug("Climate HVAC mode check: airconOnOff=%s", aircon_on)
        if not aircon_on:
            return HVACMode.OFF
        mode = self._coordinator.data.get("mode", 1)
        _LOGGER.debug("Climate HVAC mode check: mode=%s", mode)
        if mode == 1:
            return HVACMode.COOL
        elif mode == 2:
            return HVACMode.HEAT
        elif mode == 3:
            return HVACMode.FAN_ONLY
        return HVACMode.OFF

    @property
    def fan_mode(self):
        """Return the current fan mode."""
        fan_speed = self._coordinator.data.get("fanSpeed", 1)
        _LOGGER.debug("Climate fan mode check: fanSpeed=%s", fan_speed)
        if fan_speed == 1:
            return "low"
        elif fan_speed == 2:
            return "medium"
        elif fan_speed == 3:
            return "high"
        return "medium"

    async def async_set_temperature(self, **kwargs):
        """Set new target temperature."""
        if ATTR_TEMPERATURE in kwargs:
            temp = int(kwargs[ATTR_TEMPERATURE])
            _LOGGER.debug("Setting temperature to %s", temp)
            try:
                await self._api_call("setSystemData", {"centralDesiredTemp": temp})
                # Force immediate refresh to get updated state
                await self._coordinator.async_request_refresh()
            except Exception as e:
                _LOGGER.error("Failed to set temperature: %s", str(e))
                raise

    async def async_set_hvac_mode(self, hvac_mode):
        """Set new HVAC mode."""
        _LOGGER.debug("Setting HVAC mode to %s", hvac_mode)
        try:
            if hvac_mode == HVACMode.OFF:
                await self._api_call("setSystemData", {"airconOnOff": 0})
            else:
                mode_map = {
                    HVACMode.COOL: 1,
                    HVACMode.HEAT: 2,
                    HVACMode.FAN_ONLY: 3
                }
                mode = mode_map.get(hvac_mode)
                if mode is None:
                    _LOGGER.error("Unsupported HVAC mode: %s", hvac_mode)
                    return
                await self._api_call("setSystemData", {"airconOnOff": 1, "mode": mode})
            
            # Force immediate refresh to get updated state
            await self._coordinator.async_request_refresh()
        except Exception as e:
            _LOGGER.error("Failed to set HVAC mode: %s", str(e))
            raise

    async def async_set_fan_mode(self, fan_mode):
        """Set new fan mode."""
        _LOGGER.debug("Setting fan mode to %s", fan_mode)
        fan_map = {"low": 1, "medium": 2, "high": 3}
        fan_speed = fan_map.get(fan_mode)
        if fan_speed is None:
            _LOGGER.error("Unsupported fan mode: %s", fan_mode)
            return
        try:
            await self._api_call("setSystemData", {"fanSpeed": fan_speed})
            # Force immediate refresh to get updated state
            await self._coordinator.async_request_refresh()
        except Exception as e:
            _LOGGER.error("Failed to set fan mode: %s", str(e))
            raise