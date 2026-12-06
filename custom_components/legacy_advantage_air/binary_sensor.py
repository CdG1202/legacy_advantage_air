"""Binary Sensor platform for Legacy Advantage Air."""
import logging
from homeassistant.components.binary_sensor import BinarySensorEntity
from homeassistant.const import STATE_ON, STATE_OFF
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)

async def async_setup_entry(hass, entry, async_add_entities):
    """Set up binary sensor platform."""
    _LOGGER.debug("Setting up binary sensor platform for Legacy Advantage Air entry %s", entry.entry_id)
    try:
        coordinator = hass.data[DOMAIN][entry.entry_id]["coordinator"]
        api_call = hass.data[DOMAIN][entry.entry_id]["api_call"]
        
        # Extract system data
        system_data = coordinator.data
        _LOGGER.debug("System data: %s", system_data)

        # Get the number of zones from the dictionary
        number_of_zones = system_data.get("numberOfZones", 0)
        _LOGGER.debug("Number of zones from system data: %s", number_of_zones)

        # Fallback to 3 zones if numberOfZones is 0
        if number_of_zones == 0:
            _LOGGER.warning("No numberOfZones found, falling back to hardcoded 3 zones")
            number_of_zones = 3

        # Use the IP address as a system identifier for the entity_id
        system_id = entry.data["host"].replace(".", "_")
        entities = []
        for zone_number in range(1, number_of_zones + 1):
            # Use zone data from coordinator
            zone_data = system_data["zones"].get(zone_number, {"name": f"Zone {zone_number}", "state": 0, "value": 0})
            _LOGGER.debug("Using zone data for zone %s: %s", zone_number, zone_data)
            entities.append(LegacyAdvantageAirZoneBinarySensor(coordinator, api_call, entry, zone_number, zone_data, system_id))
        
        if not entities:
            _LOGGER.warning("No zones to set up for entry %s", entry.entry_id)
            return

        async_add_entities(entities)
        _LOGGER.debug("Added binary sensor entities: %s", [entity.entity_id for entity in entities])
    except Exception as e:
        _LOGGER.error("Failed to set up binary sensor platform for entry %s: %s", entry.entry_id, str(e))
        raise

class LegacyAdvantageAirZoneBinarySensor(CoordinatorEntity, BinarySensorEntity):
    """Representation of a Legacy Advantage Air zone on/off state as a binary sensor."""

    def __init__(self, coordinator, api_call, entry, zone_number, initial_zone_data, system_id):
        """Initialize the binary sensor entity."""
        super().__init__(coordinator)
        self._coordinator = coordinator
        self._api_call = api_call
        self._zone_number = zone_number
        self._system_id = system_id
        self._attr_unique_id = f"{entry.entry_id}_zone_{zone_number}_on_off"
        # Sanitize the name for the entity ID
        entity_name = initial_zone_data["name"].lower().replace(" ", "_")
        self._attr_entity_id = f"binary_sensor.{entity_name}_{system_id}_zone_on_off"
        self._attr_name = f"{initial_zone_data['name']} {system_id} Zone On/Off"  # Display name
        self._attr_device_class = "power"  # Suitable for on/off state
        _LOGGER.debug("Initialized binary sensor with unique_id: %s, entity_id: %s, name: %s", self._attr_unique_id, self._attr_entity_id, self._attr_name)

    @property
    def available(self):
        """Return if the entity is available."""
        available = self._coordinator.last_update_success
        _LOGGER.debug("Zone %s binary sensor availability: %s", self._zone_number, available)
        return available

    @property
    def is_on(self):
        """Return true if the zone is on."""
        zone_data = self._coordinator.data["zones"].get(self._zone_number, {"setting": 0})
        setting = zone_data.get("setting", 0)
        is_on = setting == 1
        _LOGGER.debug("Zone %s is_on: %s (setting: %s)", self._zone_number, is_on, setting)
        return is_on

    @property
    def state(self):
        """Return the state of the binary sensor."""
        return STATE_ON if self.is_on else STATE_OFF