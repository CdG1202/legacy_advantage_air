"""Tests for the controller client, against a fake controller that mimics the real one."""

from __future__ import annotations

import importlib.util
from pathlib import Path
import sys

import aiohttp
from aiohttp import web
from aiohttp.test_utils import TestServer
import pytest

# Load api.py on its own so the tests don't need Home Assistant installed.
_API_PATH = Path(__file__).parent.parent / "custom_components" / "legacy_advantage_air" / "api.py"
_spec = importlib.util.spec_from_file_location("legacy_api", _API_PATH)
api = importlib.util.module_from_spec(_spec)
sys.modules["legacy_api"] = api
_spec.loader.exec_module(api)

MAC = "0004a38f3dba"


def _xml(request: str, body: str) -> web.Response:
    return web.Response(
        text=f'<?xml version="1.0" encoding="UTF-8" ?><iZS10.3><request>{request}</request>'
        f"<mac>{MAC}</mac>{body}</iZS10.3>",
        content_type="text/xml",
    )


class FakeController:
    """Behaves like an iZS10.3: 3 real zones, but reports 4; zone 1 is constant."""

    def __init__(self) -> None:
        self.authenticated = False
        self.logins = 0
        self.commands: list[dict[str, str]] = []
        self.aircon_on = 1
        self.zones = {
            1: ["LOUNGE AREA", 1, 80],
            2: ["OFFICE", 1, 60],
            3: ["EVIE", 0, 70],
        }

    def app(self) -> web.Application:
        app = web.Application()
        app.router.add_get("/login", self.login)
        app.router.add_get("/getSystemData", self.get_system_data)
        app.router.add_get("/getZoneData", self.get_zone_data)
        app.router.add_get("/setZoneData", self.set_zone_data)
        app.router.add_get("/setSystemData", self.set_system_data)
        return app

    def _auth(self) -> str:
        return f"<authenticated>{int(self.authenticated)}</authenticated>"

    async def login(self, request: web.Request) -> web.Response:
        self.logins += 1
        self.authenticated = request.query.get("password") == "password"
        return _xml("login", self._auth())

    async def get_system_data(self, request: web.Request) -> web.Response:
        if not self.authenticated:
            return _xml("getSystemData", "<ack>0</ack>" + self._auth())
        return _xml(
            "getSystemData",
            self._auth() + f"<system><airconOnOff>{self.aircon_on}</airconOnOff><mode>1</mode>"
            "<fanSpeed>2</fanSpeed><centralActualTemp>23.5</centralActualTemp>"
            "<centralDesiredTemp>24.0</centralDesiredTemp><numberOfZones>4</numberOfZones>"
            "<zsConstantZone1>1</zsConstantZone1><zsConstantZone2>0</zsConstantZone2>"
            "<zsConstantZone3>0</zsConstantZone3></system>",
        )

    async def get_zone_data(self, request: web.Request) -> web.Response:
        number = int(request.query["zone"])
        if not self.authenticated or number not in self.zones:
            return _xml("getZoneData", "<ack>0</ack>" + self._auth())
        name, setting, percent = self.zones[number]
        return _xml(
            "getZoneData",
            self._auth() + f"<zone{number}><name>{name}</name><setting>{setting}</setting>"
            f"<userPercentSetting>{percent}</userPercentSetting></zone{number}>",
        )

    async def set_zone_data(self, request: web.Request) -> web.Response:
        query = dict(request.query)
        self.commands.append(query)
        ok = (
            self.authenticated
            and "zoneSetting" in query
            and not (query["zoneSetting"] == "0" and "userPercentSetting" in query)
        )
        if ok:
            zone = self.zones[int(query["zone"])]
            zone[1] = int(query["zoneSetting"])
            if "userPercentSetting" in query:
                zone[2] = int(query["userPercentSetting"])
        return _xml("setZoneData", f"<ack>{int(ok)}</ack>" + self._auth())

    async def set_system_data(self, request: web.Request) -> web.Response:
        self.commands.append(dict(request.query))
        return _xml("setSystemData", f"<ack>{int(self.authenticated)}</ack>" + self._auth())


@pytest.fixture
async def controller():
    fake = FakeController()
    server = TestServer(fake.app())
    await server.start_server()
    async with aiohttp.ClientSession() as session:
        fake.client = api.LegacyAdvantageAirApi(session, server.host, server.port, "password")
        yield fake
    await server.close()


async def test_login_returns_mac(controller):
    assert await controller.client.async_login() == MAC


async def test_wrong_password_raises_invalid_auth(controller):
    controller.client._password = "wrong"
    with pytest.raises(api.InvalidAuth):
        await controller.client.async_login()


async def test_get_state_logs_in_when_needed_and_skips_missing_zones(controller):
    state = await controller.client.async_get_state()

    assert controller.logins == 1
    assert state.mac == MAC
    assert state.aircon_on is True
    assert state.fan_speed == 2
    assert state.actual_temp == 23.5
    assert state.number_of_zones == 4
    assert state.constant_zones == (1,)
    assert sorted(state.zones) == [1, 2, 3]
    assert state.zones[3] == api.Zone(number=3, name="EVIE", is_open=False, percent=70)


async def test_close_zone_sends_zone_setting_without_percent(controller):
    await controller.client.async_close_zone(2)

    assert controller.commands[-1] == {"zone": "2", "zoneSetting": "0"}
    assert controller.zones[2][1] == 0


async def test_open_zone_sends_zone_setting_and_percent(controller):
    await controller.client.async_open_zone(3, 40)

    assert controller.commands[-1] == {"zone": "3", "zoneSetting": "1", "userPercentSetting": "40"}
    assert controller.zones[3][1:] == [1, 40]


async def test_set_system_sends_values(controller):
    await controller.client.async_set_system({"airconOnOff": 1, "mode": 2})

    assert controller.commands[-1] == {"airconOnOff": "1", "mode": "2"}


async def test_unacknowledged_command_raises():
    async def reject(request):
        return _xml("setZoneData", "<ack>0</ack><authenticated>1</authenticated>")

    server = TestServer(_single_route_app("/setZoneData", reject))
    await server.start_server()
    async with aiohttp.ClientSession() as session:
        client = api.LegacyAdvantageAirApi(session, server.host, server.port, "password")
        with pytest.raises(api.CommandRejected):
            await client.async_close_zone(2)
    await server.close()


async def test_unreachable_controller_raises_cannot_connect():
    async with aiohttp.ClientSession() as session:
        client = api.LegacyAdvantageAirApi(session, "127.0.0.1", 9, "password")
        with pytest.raises(api.CannotConnect):
            await client.async_login()


async def test_invalid_xml_raises_cannot_connect():
    async def garbage(request):
        return web.Response(text="not xml")

    server = TestServer(_single_route_app("/login", garbage))
    await server.start_server()
    async with aiohttp.ClientSession() as session:
        client = api.LegacyAdvantageAirApi(session, server.host, server.port, "password")
        with pytest.raises(api.CannotConnect):
            await client.async_login()
    await server.close()


def _single_route_app(path, handler) -> web.Application:
    app = web.Application()
    app.router.add_get(path, handler)
    return app
