"""Client for the local HTTP API of Advantage Air MyAir3 (iZS10.3) controllers.

Kept free of Home Assistant imports so it can be tested and reused on its own.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
import xml.etree.ElementTree as ET

import aiohttp

REQUEST_TIMEOUT = aiohttp.ClientTimeout(total=10)


class LegacyAdvantageAirError(Exception):
    """Base class for errors talking to the controller."""


class CannotConnect(LegacyAdvantageAirError):
    """The controller could not be reached or sent an unusable response."""


class InvalidAuth(LegacyAdvantageAirError):
    """The controller rejected the password."""


class CommandRejected(LegacyAdvantageAirError):
    """The controller answered but did not acknowledge a command."""


@dataclass(frozen=True)
class Zone:
    """State of one zone."""

    number: int
    name: str
    is_open: bool
    percent: int


@dataclass(frozen=True)
class SystemState:
    """State of the whole system, including its zones."""

    mac: str
    aircon_on: bool
    mode: int
    fan_speed: int
    actual_temp: float
    desired_temp: float
    number_of_zones: int
    constant_zones: tuple[int, ...]
    zones: dict[int, Zone]


def _text(root: ET.Element, tag: str) -> str | None:
    element = root.find(f".//{tag}")
    return element.text if element is not None else None


def _int(root: ET.Element, tag: str, default: int = 0) -> int:
    value = _text(root, tag)
    try:
        return int(value) if value is not None else default
    except ValueError:
        return default


def _float(root: ET.Element, tag: str, default: float = 0.0) -> float:
    value = _text(root, tag)
    try:
        return float(value) if value is not None else default
    except ValueError:
        return default


def _acknowledged(root: ET.Element) -> bool:
    return _text(root, "ack") == "1" or _text(root, "result") == "1"


class LegacyAdvantageAirApi:
    """Talks to one controller.

    The controller's embedded web server handles one request at a time, so all
    requests are serialised through a lock, the same way the MyAir app queues them.
    """

    def __init__(self, session: aiohttp.ClientSession, host: str, port: int, password: str) -> None:
        self._session = session
        self._base_url = f"http://{host}:{port}"
        self._password = password
        self._lock = asyncio.Lock()

    async def async_login(self) -> str:
        """Log in and return the controller's MAC address."""
        async with self._lock:
            return await self._login()

    async def async_get_state(self) -> SystemState:
        """Read the system and every zone it reports."""
        root = await self._authed_request("getSystemData")
        number_of_zones = _int(root, "numberOfZones")
        constant_zones = tuple(
            zone
            for zone in (
                _int(root, "zsConstantZone1"),
                _int(root, "zsConstantZone2"),
                _int(root, "zsConstantZone3"),
            )
            if zone > 0
        )

        zones: dict[int, Zone] = {}
        for number in range(1, number_of_zones + 1):
            zone = await self._async_get_zone(number)
            if zone is not None:
                zones[number] = zone

        return SystemState(
            mac=_text(root, "mac") or "",
            aircon_on=_int(root, "airconOnOff") == 1,
            mode=_int(root, "mode", 1),
            fan_speed=_int(root, "fanSpeed", 1),
            actual_temp=_float(root, "centralActualTemp"),
            desired_temp=_float(root, "centralDesiredTemp"),
            number_of_zones=number_of_zones,
            constant_zones=constant_zones,
            zones=zones,
        )

    async def async_set_system(self, values: dict[str, int]) -> None:
        """Change system settings, such as airconOnOff, mode, fanSpeed or centralDesiredTemp."""
        root = await self._authed_request("setSystemData", values)
        if not _acknowledged(root):
            raise CommandRejected(f"setSystemData {values} was not acknowledged")

    async def async_open_zone(self, zone: int, percent: int) -> None:
        """Open a zone at the given percentage."""
        # The write field is zoneSetting even though reads report it as setting.
        params = {"zone": zone, "zoneSetting": 1, "userPercentSetting": percent}
        root = await self._authed_request("setZoneData", params)
        if not _acknowledged(root):
            raise CommandRejected(f"Opening zone {zone} at {percent}% was not acknowledged")

    async def async_close_zone(self, zone: int) -> None:
        """Close a zone. The controller keeps its last percentage for next time."""
        # Including userPercentSetting here makes the controller reject the command.
        root = await self._authed_request("setZoneData", {"zone": zone, "zoneSetting": 0})
        if not _acknowledged(root):
            raise CommandRejected(f"Closing zone {zone} was not acknowledged")

    async def _async_get_zone(self, number: int) -> Zone | None:
        root = await self._authed_request("getZoneData", {"zone": number})
        element = root.find(f"zone{number}")
        if element is None:
            # Some controllers report more zones than they have.
            return None
        return Zone(
            number=number,
            name=(_text(element, "name") or f"Zone {number}").strip(),
            is_open=_int(element, "setting") == 1,
            percent=_int(element, "userPercentSetting"),
        )

    async def _login(self) -> str:
        root = await self._request("login", {"password": self._password})
        if _text(root, "authenticated") != "1":
            raise InvalidAuth("The controller rejected the password")
        return _text(root, "mac") or ""

    async def _authed_request(
        self, endpoint: str, params: dict[str, int] | None = None
    ) -> ET.Element:
        """Make a request, logging in once and retrying if the session has expired."""
        async with self._lock:
            root = await self._request(endpoint, params)
            if _text(root, "authenticated") == "1":
                return root
            await self._login()
            root = await self._request(endpoint, params)
            if _text(root, "authenticated") != "1":
                raise InvalidAuth(f"{endpoint} was refused after logging in")
            return root

    async def _request(
        self, endpoint: str, params: dict[str, int] | dict[str, str] | None = None
    ) -> ET.Element:
        query = {key: str(value) for key, value in (params or {}).items()}
        try:
            async with self._session.get(
                f"{self._base_url}/{endpoint}", params=query, timeout=REQUEST_TIMEOUT
            ) as response:
                if response.status != 200:
                    raise CannotConnect(f"{endpoint} returned HTTP {response.status}")
                body = await response.text()
        except (aiohttp.ClientError, TimeoutError) as err:
            raise CannotConnect(f"{endpoint} failed: {err}") from err
        try:
            return ET.fromstring(body)
        except ET.ParseError as err:
            raise CannotConnect(f"{endpoint} returned invalid XML") from err
