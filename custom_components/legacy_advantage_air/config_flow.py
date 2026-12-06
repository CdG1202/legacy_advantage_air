"""Config flow for Legacy Advantage Air."""
import logging
from homeassistant import config_entries
import voluptuous as vol
from .const import DOMAIN, CONF_HOST, CONF_PORT, CONF_PASSWORD, DEFAULT_PORT

_LOGGER = logging.getLogger(__name__)

class LegacyAdvantageAirConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Legacy Advantage Air."""
    VERSION = 1  # Config flow version for migration tracking

    def __init__(self):
        """Initialize the config flow."""
        _LOGGER.debug("Initializing LegacyAdvantageAirConfigFlow for domain: %s", DOMAIN)

    async def async_step_user(self, user_input=None):
        """Handle the initial step."""
        _LOGGER.debug("Starting async_step_user with user_input: %s", user_input)
        if user_input is not None:
            _LOGGER.debug("Creating config entry with data: %s", user_input)
            return self.async_create_entry(title="Legacy Advantage Air", data=user_input)
        
        _LOGGER.debug("Showing config form")
        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema({
                vol.Required(CONF_HOST): str,
                vol.Required(CONF_PORT, default=DEFAULT_PORT): int,
                vol.Required(CONF_PASSWORD): str
            })
        )