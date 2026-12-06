"""Advantage Air Legacy Integration."""
import logging
import asyncio
import aiohttp
import importlib
from homeassistant.core import HomeAssistant
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST, CONF_PORT, CONF_PASSWORD
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.exceptions import ConfigEntryNotReady
import xml.etree.ElementTree as ET
from datetime import timedelta
import time
from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)

async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry):
    """Set up Advantage Air Legacy from a config entry."""
    host = entry.data[CONF_HOST]
    port = entry.data[CONF_PORT]
    password = entry.data[CONF_PASSWORD]

    api_session = async_get_clientsession(hass)
    auth_lock = asyncio.Lock()
    last_auth_time = {"time": 0}
    last_state = {"airconOnOff": None, "mode": None, "fanSpeed": None}

    async def login(current_session: aiohttp.ClientSession):
        """Log in. Skips if authenticated within the last 2 seconds, to avoid duplicate logins from concurrent calls."""
        async with auth_lock:
            current_time = time.time()
            if current_time - last_auth_time["time"] < 2:
                return True

            login_url = f"http://{host}:{port}/login"
            login_params = {"password": password}
            _LOGGER.info("[%s:%s] Authenticating", host, port)
            async with current_session.get(login_url, params=login_params, timeout=5) as response:
                if response.status != 200:
                    raise Exception(f"HTTP {response.status}")
                text = await response.text()
                if "<authenticated>1</authenticated>" not in text:
                    raise Exception("Login failed")
                last_auth_time["time"] = current_time
                _LOGGER.info("[%s:%s] Authenticated", host, port)
                return True

    def log_session_expiry():
        """Record how long the previous session lasted, to establish the controller's real session timeout."""
        if last_auth_time["time"] > 0:
            elapsed = time.time() - last_auth_time["time"]
            _LOGGER.info("[%s:%s] Session expired after %.0f seconds", host, port, elapsed)

    async def get_system_data(current_session: aiohttp.ClientSession):
        """Fetch system data, re-authenticating only if the response says we're not authenticated."""
        max_attempts = 2

        for attempt in range(max_attempts):
            try:
                url = f"http://{host}:{port}/getSystemData"
                async with current_session.get(url, timeout=5) as response:
                    if response.status != 200:
                        raise Exception(f"HTTP {response.status}")
                    text = await response.text()
                    if not text.strip():
                        raise Exception("Empty response")

                    if "<authenticated>1</authenticated>" not in text:
                        log_session_expiry()
                        if attempt < max_attempts - 1:
                            await login(current_session)
                            continue
                        return None

                    root = ET.fromstring(text)

                    def get_int(element, default=0):
                        return int(element.text) if element is not None and element.text is not None else default
                    def get_float(element, default=0.0):
                        return float(element.text) if element is not None and element.text is not None else default

                    system_data = {
                        "airconOnOff": get_int(root.find(".//airconOnOff")),
                        "fanSpeed": get_int(root.find(".//fanSpeed"), 1),
                        "mode": get_int(root.find(".//mode"), 1),
                        "centralActualTemp": get_float(root.find(".//centralActualTemp"), 25.0),
                        "centralDesiredTemp": get_float(root.find(".//centralDesiredTemp"), 25.0),
                        "numberOfZones": get_int(root.find(".//numberOfZones"), 4),
                        "constantZones": [z for z in [
                            get_int(root.find(".//zsConstantZone1")),
                            get_int(root.find(".//zsConstantZone2")),
                            get_int(root.find(".//zsConstantZone3")),
                        ] if z > 0],
                        "zones": {}
                    }

                    state_changed = (
                        last_state["airconOnOff"] is not None and
                        (last_state["airconOnOff"] != system_data["airconOnOff"] or
                         last_state["mode"] != system_data["mode"] or
                         last_state["fanSpeed"] != system_data["fanSpeed"])
                    )
                    if state_changed:
                        _LOGGER.info("[%s:%s] State change: aircon=%s->%s mode=%s->%s fan=%s->%s",
                                    host, port,
                                    last_state["airconOnOff"], system_data["airconOnOff"],
                                    last_state["mode"], system_data["mode"],
                                    last_state["fanSpeed"], system_data["fanSpeed"])

                    last_state["airconOnOff"] = system_data["airconOnOff"]
                    last_state["mode"] = system_data["mode"]
                    last_state["fanSpeed"] = system_data["fanSpeed"]

                    _LOGGER.debug("[%s:%s] aircon=%s mode=%s fan=%s temp=%.1f",
                                 host, port, system_data["airconOnOff"], system_data["mode"],
                                 system_data["fanSpeed"], system_data["centralActualTemp"])

                    for zone_number in range(1, system_data["numberOfZones"] + 1):
                        zone_data_item = await get_zone_data(current_session, zone_number)
                        if zone_data_item:
                            system_data["zones"][zone_number] = zone_data_item
                        else:
                            system_data["zones"][zone_number] = {"name": f"Zone {zone_number}", "setting": 0, "userPercentSetting": 0}

                    return system_data

            except Exception as e:
                _LOGGER.error("[%s:%s] Fetch error (attempt %s/%s): %s", host, port, attempt + 1, max_attempts, str(e))
                if attempt == max_attempts - 1:
                    return None
                await asyncio.sleep(1)

        return None

    async def get_zone_data(current_session: aiohttp.ClientSession, zone_number):
        """Fetch data for a specific zone."""
        try:
            url = f"http://{host}:{port}/getZoneData?zone={zone_number}"
            async with current_session.get(url, timeout=5) as response:
                if response.status != 200:
                    return None
                text = await response.text()
                if "<authenticated>1</authenticated>" not in text:
                    return None
                root = ET.fromstring(text)
                zone_element = root.find(f"zone{zone_number}")
                if zone_element is None:
                    return None
                def get_int(element, default=0):
                    return int(element.text) if element is not None and element.text is not None else default
                return {
                    "name": zone_element.find("name").text if zone_element.find("name") is not None else f"Zone {zone_number}",
                    "setting": get_int(zone_element.find("setting"), 0),
                    "userPercentSetting": get_int(zone_element.find("userPercentSetting"), 0)
                }
        except Exception:
            return None

    async def set_system_data(current_session: aiohttp.ClientSession, data):
        """Set system data, re-authenticating only if the initial attempt is rejected."""
        url_params = "&".join([f"{key}={value}" for key, value in data.items()])
        url = f"http://{host}:{port}/setSystemData?{url_params}"

        for attempt in range(2):
            async with current_session.get(url, timeout=5) as response:
                if response.status != 200:
                    raise Exception(f"HTTP {response.status}")
                text = await response.text()
                if "<authenticated>1</authenticated>" not in text:
                    log_session_expiry()
                    if attempt == 0:
                        await login(current_session)
                        continue
                    raise Exception("Authentication failed")
                root = ET.fromstring(text)
                result = root.find("result")
                ack = root.find("ack")
                if (result is not None and result.text == "1") or (ack is not None and ack.text == "1"):
                    _LOGGER.info("[%s:%s] Set system data: %s", host, port, data)
                    return
                raise Exception("No success confirmation")

    async def set_zone_data(current_session: aiohttp.ClientSession, zone, setting, userPercentSetting):
        """Set zone data, re-authenticating only if the initial attempt is rejected."""
        coordinator = hass.data[DOMAIN].get(entry.entry_id, {}).get("coordinator")
        if coordinator is None or coordinator.data.get("airconOnOff", 0) == 0:
            _LOGGER.warning("[%s:%s] Cannot set zone %s: aircon is off", host, port, zone)
            return

        # Write field is zoneSetting (read field is setting); the controller rejects zone-off if a percent is included
        if setting == 1:
            url = f"http://{host}:{port}/setZoneData?zone={zone}&zoneSetting=1&userPercentSetting={userPercentSetting}"
        else:
            url = f"http://{host}:{port}/setZoneData?zone={zone}&zoneSetting=0"

        for attempt in range(2):
            async with current_session.get(url, timeout=5) as response:
                if response.status != 200:
                    raise Exception(f"HTTP {response.status}")
                text = await response.text()
                if "<authenticated>1</authenticated>" not in text:
                    log_session_expiry()
                    if attempt == 0:
                        await login(current_session)
                        continue
                    raise Exception("Authentication failed")
                root = ET.fromstring(text)
                result = root.find("result")
                ack = root.find("ack")
                if (result is not None and result.text == "1") or (ack is not None and ack.text == "1"):
                    _LOGGER.info("[%s:%s] Set zone %s: setting=%s percent=%s", host, port, zone, setting, userPercentSetting)
                    return
                raise Exception("No success confirmation")

    async def async_update_data():
        """Coordinator update method."""
        system_data = await get_system_data(api_session)
        if system_data is None:
            raise UpdateFailed(f"Failed to fetch data for {host}:{port}")
        return system_data

    try:
        await login(api_session)
    except Exception as e:
        raise ConfigEntryNotReady(f"Cannot connect to {host}:{port}: {e}") from e

    coordinator = DataUpdateCoordinator(
        hass,
        _LOGGER,
        name=f"Advantage Air Legacy ({host})",
        update_method=async_update_data,
        update_interval=timedelta(minutes=2),
    )

    hass.data.setdefault(DOMAIN, {})
    hass.data[DOMAIN][entry.entry_id] = {
        "coordinator": coordinator,
        "api_call": lambda method, data, current_api_session=api_session: {
            "setSystemData": lambda: set_system_data(current_api_session, data),
            "setZoneData": lambda: set_zone_data(current_api_session, data["zone"], data.get("setting", 1), data.get("userPercentSetting", 0)),
            "getZoneData": lambda: get_zone_data(current_api_session, data["zone"])
        }[method]()
    }

    await coordinator.async_config_entry_first_refresh()

    async def async_force_refresh(call):
        """Force refresh."""
        await coordinator.async_request_refresh()

    if not hass.services.has_service(DOMAIN, "force_refresh"):
        hass.services.async_register(DOMAIN, "force_refresh", async_force_refresh)

    platforms = ["climate", "fan", "binary_sensor"]
    for platform in platforms:
        module_path = f"custom_components.{DOMAIN}.{platform}"
        await hass.async_add_import_executor_job(importlib.import_module, module_path)

    await hass.config_entries.async_forward_entry_setups(entry, platforms)
    return True

async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry):
    """Unload a config entry."""
    platforms = ["climate", "fan", "binary_sensor"]
    unload_ok = await hass.config_entries.async_unload_platforms(entry, platforms)
    if unload_ok and DOMAIN in hass.data and entry.entry_id in hass.data[DOMAIN]:
        del hass.data[DOMAIN][entry.entry_id]
    return unload_ok