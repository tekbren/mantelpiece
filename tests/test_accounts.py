"""Approved sources and personal accounts, through the same commands the page sends. Home Assistant is stubbed."""
import asyncio
import importlib
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import MagicMock

for name in ("voluptuous", "aiohttp", "homeassistant", "homeassistant.components", "homeassistant.components.http",
             "homeassistant.components.http.auth", "homeassistant.helpers", "homeassistant.helpers.aiohttp_client",
             "homeassistant.helpers.storage", "homeassistant.config_entries"):
    sys.modules[name] = MagicMock()
websocket_api = types.SimpleNamespace(websocket_command=lambda schema: lambda f: f, async_response=lambda f: f,
                                      require_admin=lambda f: f, async_register_command=None)
sys.modules["homeassistant.components"].websocket_api = websocket_api
sys.modules["homeassistant.components.http"].HomeAssistantView = object
sys.path.insert(0, str(Path(__file__).parents[1] / "custom_components"))
m = importlib.import_module("mantelpiece")

PASSWORD = "not-a-real-password"


class Nas:
    """Stands in for a server: the user name decides what is there."""
    up = True

    def __init__(self, session, url, username, password, device_id=None):
        self.user, self.password, self.device_id = username, password, device_id

    async def login(self, otp=None):
        if self.password != PASSWORD:
            raise RuntimeError("wrong")

    async def own_albums(self):
        if not Nas.up:
            raise OSError
        return {"1": {"name": f"{self.user}'s holiday", "album_id": 1}}


class Store:
    async def async_save(self, data):
        pass


class Connection:
    def __init__(self, user, admin=False):
        self.user = types.SimpleNamespace(id=user, is_admin=admin)
        self.result = self.error = None

    def send_result(self, ident, result=None):
        self.result = result

    def send_error(self, ident, code, message):
        self.error = code


class Accounts(unittest.TestCase):
    def setUp(self):
        m.Synology, Nas.up = Nas, True
        entry = types.SimpleNamespace(data={"verify_ssl": True})

        async def users():
            return []

        hass = types.SimpleNamespace(data={}, auth=types.SimpleNamespace(async_get_users=users))
        self.hub = m.Hub(hass, entry)
        self.hub.store = Store()
        self.hass = hass
        hass.data[m.DOMAIN] = self.hub

    def send(self, command, user, admin=False, **msg):
        connection = Connection(user, admin)
        asyncio.run(command(self.hass, connection, {"id": 1, **msg}))
        return connection

    def approve(self):
        self.send(m.ws_server, "boss", True, name="Home NAS", url="https://nas.example:5001", verify_ssl=True)
        return next(iter(self.hub.data["servers"]))

    def join(self, user, password=PASSWORD):
        return self.send(m.ws_account, user, server=self.approve() if not self.hub.data["servers"] else next(iter(self.hub.data["servers"])),
                         username=user, password=password)

    def test_only_tidy_addresses_are_approved(self):
        for url in ("ftp://nas", "https://user:pw@nas", "https://nas/?a=1", "nas.local", ""):
            self.assertEqual(self.send(m.ws_server, "boss", True, name="", url=url, verify_ssl=True).error, "invalid_address", url)
        self.assertEqual(self.hub.data["servers"], {})

    def test_an_account_needs_an_approved_source_and_a_good_password(self):
        self.assertEqual(self.send(m.ws_account, "alex", server="nosuch", username="a", password=PASSWORD).error, "invalid_account")
        self.assertEqual(self.join("alex", "wrong").error, "cannot_connect")
        self.assertEqual(self.hub.data["accounts"], {})

    def test_albums_belong_to_the_person_and_stay_private(self):
        self.assertIsNone(self.join("alex").error)
        mine = self.send(m.ws_get, "alex").result
        self.assertEqual([(a["name"], a["owner"], a["personal"]) for a in mine["albums"]], [("alex's holiday", "alex", True)])
        for who, admin in (("jo", False), ("boss", True)):
            seen = self.send(m.ws_get, who, admin).result
            self.assertEqual((seen["albums"], seen["accounts"]), ([], []), who)
        self.assertNotIn(PASSWORD, str(mine))
        key = mine["albums"][0]["key"]
        self.assertEqual(self.send(m.ws_owner, "boss", True, key=key, owner="jo").error, "unauthorized")
        ident = mine["accounts"][0]["id"]
        self.assertEqual(self.send(m.ws_account, "jo", remove=ident).error, "unauthorized")
        self.assertEqual(self.send(m.ws_account, "boss", True, remove=ident).error, "unauthorized")

    def test_a_screen_cannot_have_an_account(self):
        m.rules.set_screen(self.hub.data, "fridge", "Fridge", None)
        self.assertEqual(self.join("fridge").error, "unauthorized")

    def test_an_outage_keeps_the_ticks_and_signing_in_again_does_too(self):
        m.rules.set_screen(self.hub.data, "fridge", "Fridge", None)
        self.join("alex")
        key = next(iter(self.hub.data["albums"]))
        self.send(m.ws_show, "alex", key=key, screens=["fridge"])
        Nas.up = False
        asyncio.run(self.hub.refresh(force=True))
        self.assertEqual(m.rules.visible(self.hub.data, "fridge"), [key])
        self.assertTrue(self.send(m.ws_get, "alex").result["accounts"][0]["down"])
        Nas.up = True
        self.join("alex")
        self.assertEqual(len(self.hub.data["accounts"]), 1)
        self.assertEqual(m.rules.visible(self.hub.data, "fridge"), [key])

    def test_removing_a_source_removes_its_accounts_and_albums(self):
        self.join("alex")
        self.send(m.ws_server, "boss", True, remove=next(iter(self.hub.data["servers"])))
        self.assertEqual((self.hub.data["accounts"], self.hub.data["albums"]), ({}, {}))


if __name__ == "__main__":
    unittest.main()
