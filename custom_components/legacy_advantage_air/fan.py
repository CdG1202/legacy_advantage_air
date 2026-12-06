"""Fan platform for Legacy Advantage Air."""
import logging
from homeassistant.components.fan import FanEntity, FanEntityFeature
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)

async def async_setup_entry(hass, entry, async_add_entities):
    """Set up fan platform."""
    _LOGGER.debug("Setting up fan platform for Legacy Advantage Air entry %s", entry.entry_id)
    try:
        coordinator = hass.data[DOMAIN][entry.entry_id]["coordinator"]
        api_call = hass.data[DOMAIN][entry.entry_id]["api_call"]

        system_data = coordinator.data
        _LOGGER.debug("System data: %s", system_data)

        number_of_zones = system_data.get("numberOfZones", 0)
        _LOGGER.debug("Number of zones from system data: %s", number_of_zones)

        if number_of_zones == 0:
            _LOGGER.warning("No numberOfZones found, falling back to hardcoded 3 zones")
            number_of_zones = 3

        constant_zones = system_data.get("constantZones", [])
        _LOGGER.debug("Constant zones: %s", constant_zones)

        system_id = entry.data["host"].replace(".", "_")
        entities = []
        for zone_number in range(1, number_of_zones + 1):
            zone_data = system_data["zones"].get(zone_number, {"name": f"Zone {zone_number}", "setting": 0, "userPercentSetting": 0})
            _LOGGER.debug("Using zone data for zone %s: %s", zone_number, zone_data)
            is_constant = zone_number in constant_zones
            entities.append(LegacyAdvantageAirZoneFan(coordinator, api_call, entry, zone_number, zone_data, system_id, is_constant))

        if not entities:
            _LOGGER.warning("No zones to set up for entry %s", entry.entry_id)
            return

        async_add_entities(entities)
        _LOGGER.debug("Added zone fan entities: %s", [entity.entity_id for entity in entities])
    except Exception as e:
        _LOGGER.error("Failed to set up fan platform for entry %s: %s", entry.entry_id, str(e))
        raise

class LegacyAdvantageAirZoneFan(CoordinatorEntity, FanEntity):
    """Representation of a Legacy Advantage Air zone as a fan entity with speed control."""

    def __init__(self, coordinator, api_call, entry, zone_number, initial_zone_data, system_id, is_constant=False):
        """Initialize the zone fan entity."""
        super().__init__(coordinator)
        self._coordinator = coordinator
        self._api_call = api_call
        self._zone_number = zone_number
        self._system_id = system_id
        self._is_constant = is_constant
        self._attr_unique_id = f"{entry.entry_id}_zone_{zone_number}_fan"
        entity_name = initial_zone_data["name"].lower().replace(" ", "_")
        self._attr_entity_id = f"fan.{entity_name}_{system_id}_zone"
        self._attr_name = f"{initial_zone_data['name']} {system_id} Zone"
        self._attr_icon = "mdi:air-conditioner"
        features = FanEntityFeature.SET_SPEED | FanEntityFeature.TURN_ON
        if not is_constant:
            features |= FanEntityFeature.TURN_OFF
        self._attr_supported_features = features
        _LOGGER.debug("Initialized zone fan entity: %s (constant=%s)", self._attr_unique_id, is_constant)

    @property
    def available(self):
        """Return if the entity is available."""
        available = self._coordinator.last_update_success
        _LOGGER.debug("Zone %s fan availability: %s", self._zone_number, available)
        return available

    @property
    def is_on(self):
        """Return true if the zone is on (aircon is on AND zone damper is open)."""
        aircon_on = self._coordinator.data.get("airconOnOff", 0)
        zone_data = self._coordinator.data["zones"].get(self._zone_number, {"setting": 0})
        zone_setting = zone_data.get("setting", 0)
        is_on = aircon_on == 1 and zone_setting == 1
        _LOGGER.debug("Zone %s is_on: %s (airconOnOff: %s, zone_setting: %s)", self._zone_number, is_on, aircon_on, zone_setting)
        return is_on

    @property
    def percentage(self):
        """Return the current speed percentage of the fan (maps to zone openness)."""
        zone_data = self._coordinator.data["zones"].get(self._zone_number, {"userPercentSetting": 0})
        user_percent_setting = zone_data.get("userPercentSetting", 0)
        _LOGGER.debug("Zone %s percentage: %s%%", self._zone_number, user_percent_setting)
        return user_percent_setting

    @property
    def speed_count(self):
        """Return the number of speeds the fan supports."""
        return 100

    def _snap_percentage(self, percentage: int) -> int:
        """Snap percentage to nearest valid increment supported by the hardware (10% steps)."""
        if percentage <= 0:
            return 0
        snapped = max(10, round(percentage / 10) * 10)
        return min(100, snapped)

    async def async_set_percentage(self, percentage):
        """Set the speed percentage of the fan (maps to zone openness)."""
        original_percentage = int(percentage)
        user_percent_setting = self._snap_percentage(original_percentage)
        setting = 1 if user_percent_setting > 0 else 0

        _LOGGER.info(
            "Setting zone %s percentage: requested %d%% → snapped to %d%% (setting: %s)",
            self._zone_number, original_percentage, user_percent_setting, setting
        )

        try:
            await self._api_call("setZoneData", {
                "zone": self._zone_number,
                "setting": setting,
                "userPercentSetting": user_percent_setting
            })
            await self._coordinator.async_request_refresh()
        except Exception as e:
            _LOGGER.error("Failed to set percentage for zone %s: %s", self._zone_number, str(e))
            raise

    async def async_turn_on(self, percentage=None, preset_mode=None, **kwargs):
        """Turn the zone on, restoring its saved percentage or defaulting to 100%."""
        if percentage is not None:
            user_percent_setting = self._snap_percentage(int(percentage))
        else:
            zone_data = self._coordinator.data["zones"].get(self._zone_number, {})
            saved_percent = zone_data.get("userPercentSetting", 0)
            user_percent_setting = saved_percent if saved_percent > 0 else 100

        _LOGGER.info("Turning on zone %s at %d%%", self._zone_number, user_percent_setting)

        try:
            await self._api_call("setZoneData", {
                "zone": self._zone_number,
                "setting": 1,
                "userPercentSetting": user_percent_setting
            })
            await self._coordinator.async_request_refresh()
        except Exception as e:
            _LOGGER.error("Failed to turn on zone %s: %s", self._zone_number, str(e))
            raise

    async def async_turn_off(self, **kwargs):
        """Turn the zone off."""
        _LOGGER.info("Turning off zone %s", self._zone_number)
        try:
            await self._api_call("setZoneData", {
                "zone": self._zone_number,
                "setting": 0,
                "userPercentSetting": 0
            })
            await self._coordinator.async_request_refresh()
        except Exception as e:
            _LOGGER.error("Failed to turn off zone %s: %s", self._zone_number, str(e))
            raise
