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
             "homeassistant.helpers.storage", "homeassistant.config_entries", "homeassistant.auth"):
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
    signed_out = 0

    def __init__(self, session, url, username, password, device_id=None):
        self.user, self.password, self.device_id = username, password, device_id

    async def login(self, otp=None):
        if self.password != PASSWORD:
            raise RuntimeError("wrong")

    async def logout(self):
        Nas.signed_out += 1

    shared_with = {}     # albums other people shared with the account

    async def albums(self):
        if not Nas.up:
            raise OSError
        return dict(Nas.shared_with)

    async def own_albums(self):
        if not Nas.up:
            raise OSError
        return {"1": {"name": f"{self.user}'s holiday", "album_id": 1}}

    shared_ok = True

    async def check_shared(self):
        if not Nas.shared_ok:
            raise RuntimeError("801")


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
        m.Synology, m.new_session, Nas.up, Nas.signed_out = Nas, lambda hass, verify: None, True, 0
        entry = types.SimpleNamespace(data={"verify_ssl": True})

        async def users():
            return []

        hass = types.SimpleNamespace(data={}, auth=types.SimpleNamespace(async_get_users=users, async_get_user=self.find_user))
        self.hub = m.Hub(hass, entry)
        self.hub.store = self.hub.seen_store = Store()
        self.hass = hass
        hass.data[m.DOMAIN] = self.hub

    deleted = ()

    async def find_user(self, user):
        return None if user in self.deleted else user

    def send(self, command, user, admin=False, /, **msg):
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

    def test_albums_shared_with_an_account_are_listed_and_the_pass_phrase_stays_on_the_server(self):
        Nas.shared_with = {"9": {"name": "Grandma's", "passphrase": "open-sesame"}}
        self.addCleanup(setattr, Nas, "shared_with", {})
        self.assertIsNone(self.join("alex").error)
        mine = self.send(m.ws_get, "alex").result
        self.assertEqual(sorted((a["name"], a["owner"], a["screens"]) for a in mine["albums"]),
                         [("Grandma's", "alex", []), ("alex's holiday", "alex", [])])
        self.assertNotIn("open-sesame", str(mine))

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


    def test_guessing_is_limited(self):
        for _ in range(5):
            self.assertEqual(self.join("alex", "wrong").error, "cannot_connect")
        self.assertEqual(self.join("alex", "wrong").error, "too_many")
        self.assertEqual(self.join("alex").error, "too_many")
        self.assertIsNone(self.join("jo").error)

    def test_a_deleted_user_takes_their_password_and_photos_along(self):
        m.rules.set_screen(self.hub.data, "fridge", "Fridge", None)
        self.join("alex")
        self.send(m.ws_show, "alex", key=next(iter(self.hub.data["albums"])), screens=["fridge"])
        asyncio.run(self.hub.forget_user("alex"))
        self.assertEqual((self.hub.data["accounts"], self.hub.data["albums"]), ({}, {}))
        self.assertNotIn(PASSWORD, str(self.hub.data))

    def test_a_refused_password_is_not_tried_again(self):
        self.join("alex")
        ident = next(iter(self.hub.data["accounts"]))
        calls = []

        async def refuse(nas):
            calls.append(1)
            raise m.SignInRefused(400)

        for _ in range(3):
            with self.assertRaises(m.SignInRefused):
                asyncio.run(self.hub.signed_in(ident, refuse))
        self.assertEqual(len(calls), 1)
        self.assertTrue(self.send(m.ws_get, "alex").result["accounts"][0]["refused"])
        self.join("alex")
        self.assertNotIn("refused", self.hub.data["accounts"][ident])

    def test_someone_with_accounts_cannot_be_made_a_screen(self):
        self.join("alex")
        boss = Connection("boss", True)
        asyncio.run(m.ws_screen(self.hass, boss, {"id": 1, "user": "alex", "name": "Alex", "owner": None, "remove": False}))
        self.assertEqual(boss.error, "has_accounts")

    def test_removing_your_account_signs_it_out(self):
        self.join("alex")
        self.send(m.ws_account, "alex", remove=next(iter(self.hub.data["accounts"])))
        self.assertEqual((self.hub.data["accounts"], Nas.signed_out), ({}, 1))

    def test_ticks_do_not_move_to_another_household_nas(self):
        data = m.rules.empty()
        data["albums"] = {"syn:7": {"owner": "alex", "screens": ["fridge"]}}
        m.rules.household(data, "https://a|screens")
        self.assertIn("syn:7", data["albums"])
        m.rules.household(data, "https://b|screens")
        self.assertEqual(data["albums"], {})

    def test_screens_are_not_told_about_servers(self):
        self.approve()
        m.rules.set_screen(self.hub.data, "fridge", "Fridge", None)
        m.rules.set_screen(self.hub.data, "bed", "Bed", "jo")
        seen = self.send(m.ws_get, "fridge").result
        self.assertEqual((seen["servers"], list(seen["screens"])), ({}, ["fridge"]))


    def test_only_a_refused_sign_in_stops_an_account(self):
        self.join("alex")
        ident = next(iter(self.hub.data["accounts"]))

        async def fails(nas):
            raise importlib.import_module("mantelpiece.synology").SynologyError(404)

        with self.assertRaises(Exception):
            asyncio.run(self.hub.signed_in(ident, fails))
        self.assertNotIn("refused", self.hub.data["accounts"][ident])

    def test_nothing_is_written_after_unloading(self):
        writes = []

        class Counting(Store):
            async def async_save(self, data):
                writes.append(1)

        self.hub.store = self.hub.seen_store = Counting()
        asyncio.run(self.hub.close())
        before = len(writes)
        self.join("alex")
        self.assertEqual(len(writes), before)

    def test_asking_again_and_again_does_not_ask_the_servers_again(self):
        self.join("alex")
        asked = []

        async def count():
            asked.append(1)

        self.hub._refresh = count
        for _ in range(5):
            self.send(m.ws_get, "alex")
        self.assertEqual(asked, [])

    def test_someone_deleted_while_signing_in_is_not_stored(self):
        self.deleted = ("alex",)
        self.assertEqual(self.join("alex").error, "unauthorized")
        self.assertEqual(self.hub.data["accounts"], {})


    def ticked_album(self):
        m.rules.set_screen(self.hub.data, "fridge", "Fridge", None)
        self.join("alex")
        key = next(iter(self.hub.data["albums"]))
        self.send(m.ws_show, "alex", key=key, screens=["fridge"])
        return key

    def test_many_requests_at_once_list_an_album_only_once(self):
        self.ticked_album()
        asked = []

        async def listing(key):
            asked.append(key)
            await asyncio.sleep(0)
            return [((1, "k"), 0)]

        async def many():
            self.hub._list = listing
            await asyncio.gather(*(self.hub.next_photo("fridge") for _ in range(20)))

        asyncio.run(many())
        self.assertEqual(len(asked), 1)

    def test_an_unreachable_server_is_asked_once_not_for_every_picture(self):
        self.ticked_album()
        asked = []

        async def listing(key):
            asked.append(key)
            raise OSError

        self.hub._list = listing
        for _ in range(5):
            found, offline, total = asyncio.run(self.hub.next_photo("fridge"))
            self.assertEqual((found, offline, total), (None, 1, 1))
        self.assertEqual(len(asked), 1)


    def test_only_the_owner_gets_pictures_of_a_personal_album(self):
        key = self.ticked_album()
        async def listing(k):
            return [((n, "k"), n) for n in range(20)]
        self.hub._list = listing
        mine = self.send(m.ws_sample, "alex", key=key).result
        self.assertEqual((mine["total"], len(mine["urls"])), (20, 6))
        self.assertEqual(sorted(v[2][0] for v in self.hub.links.values()), list(range(14, 20)))
        for who, admin in (("jo", False), ("boss", True), ("fridge", False)):
            self.assertEqual(self.send(m.ws_sample, who, admin, key=key).error, "unauthorized", who)

    def test_an_administrator_may_look_at_a_shared_album_only_until_it_has_an_owner(self):
        data = m.rules.empty()
        data["albums"] = {"dir:1": {"owner": None, "screens": []}}
        self.assertTrue(m.rules.may_preview(data, "boss", True, "dir:1"))
        self.assertFalse(m.rules.may_preview(data, "jo", False, "dir:1"))
        data["albums"]["dir:1"]["owner"] = "jo"
        self.assertFalse(m.rules.may_preview(data, "boss", True, "dir:1"))
        self.assertTrue(m.rules.may_preview(data, "jo", False, "dir:1"))

    def test_an_album_that_cannot_be_listed_says_so(self):
        key = self.ticked_album()
        async def listing(k):
            raise OSError
        self.hub._list = listing
        self.assertEqual(self.send(m.ws_sample, "alex", key=key).result, {"total": None, "urls": []})

    def test_screen_settings_change_only_what_is_sent_and_stay_within_limits(self):
        m.rules.set_screen(self.hub.data, "fridge", "Fridge", None)
        def change(**msg):
            return self.send(m.ws_settings, "boss", True, user="fridge", **msg)
        self.assertIsNone(change(look={"every": 99999, "ocd": True, "bogus": 1}).error)
        screen = self.hub.data["screens"]["fridge"]
        self.assertEqual((screen["look"]["every"], screen["look"]["ocd"], screen["look"]["show_clock"]), (3600, True, True))
        self.assertNotIn("bogus", screen["look"])
        change(look={"show_clock": False, "weather_entity": "weather.home"})
        change(look={"weather_entity": ""})
        screen = self.hub.data["screens"]["fridge"]
        self.assertEqual((screen["look"]["ocd"], screen["look"]["show_clock"]), (True, False))
        self.assertNotIn("weather_entity", screen["look"])
        self.assertEqual(change(play={"order": "sideways"}).error, "invalid_setting")
        self.assertIsNone(change(play={"order": "ordered"}, name="  ").error)
        screen = self.hub.data["screens"]["fridge"]
        self.assertEqual((screen["play"]["order"], screen["name"]), ("ordered", "Fridge"))
        self.assertEqual(self.send(m.ws_settings, "boss", True, user="gone", name="x").error, "unknown_screen")

    def test_making_a_screen_personal_takes_other_peoples_albums_off(self):
        key = self.ticked_album()
        self.send(m.ws_settings, "boss", True, user="fridge", owner="jo")
        self.assertEqual(self.hub.data["albums"][key]["screens"], [])

    def test_a_screen_needs_a_real_user(self):
        self.deleted = ("gone",)
        for user in ("", "gone"):
            self.assertEqual(self.send(m.ws_screen, "boss", True, user=user, name="x", owner=None, remove=False).error, "unknown_user", user)
        self.assertEqual(self.hub.data["screens"], {})

    def status(self, token, user, admin=False):
        class Request(dict):
            app = {m.KEY_HASS: self.hass}
        answer = []
        m.web.Response = lambda **kw: answer.append(kw.get("status", 200))
        request = Request(hass_user=types.SimpleNamespace(id=user, is_admin=admin))
        asyncio.run(m.PhotoView().get(request, token))
        return answer[-1]

    def test_a_picture_link_is_checked_again_every_time_it_is_used(self):
        key = self.ticked_album()

        async def picture(k, ref):
            return b"x", "image/jpeg"

        self.hub.image = picture
        self.hub.link("alex", key, (1, "k"), 600, True)
        sample = next(iter(self.hub.links))
        self.hub.link("fridge", key, (1, "k"), 60)
        shown = next(t for t in self.hub.links if t != sample)
        self.assertEqual((self.status(sample, "alex"), self.status(shown, "fridge")), (200, 200))
        self.assertEqual((self.status(sample, "boss", True), self.status(shown, "alex")), (404, 404))     # somebody else's link
        self.send(m.ws_show, "alex", key=key, screens=[])
        self.assertEqual((self.status(sample, "alex"), self.status(shown, "fridge")), (200, 404))
        self.send(m.ws_account, "alex", remove=next(iter(self.hub.data["accounts"])))
        self.assertEqual(self.status(sample, "alex"), 404)


class SharedSpace(unittest.TestCase):
    def test_only_the_owner_switches_and_the_source_changes(self):
        async def go():
            hub = m.Hub.__new__(m.Hub)
            hub.data, hub.store, hub.closed, hub.lists, hub.down = m.rules.empty(), Store(), False, {}, set()
            hub.nas, hub.refused, hub.lock, hub.synced = None, False, None, 0
            hub.clients = {"a1": Nas(None, "", "kit", PASSWORD)}
            hub.data["accounts"]["a1"] = {"user": "u1", "server": "s", "username": "kit", "password": PASSWORD}
            hass = types.SimpleNamespace(data={m.DOMAIN: hub})

            async def switch(user, space):
                connection = Connection(user)
                await m.ws_space(hass, connection, {"id": 1, "account": "a1", "space": space})
                return connection.error

            await hub.refresh(force=True)
            self.assertEqual(list(hub.data["albums"]), ["acc:a1:1"])
            self.assertEqual(await switch("someone else", "shared"), "unauthorized")
            Nas.shared_ok = False
            self.assertEqual(await switch("u1", "shared"), "no_shared_space")
            self.assertEqual(list(hub.data["albums"]), ["acc:a1:1"])
            Nas.shared_ok = True
            self.assertIsNone(await switch("u1", "shared"))
            self.assertEqual(list(hub.data["albums"]), ["acc:a1:shared"])
            self.assertEqual(hub.data["albums"]["acc:a1:shared"]["owner"], "u1")
            self.assertIsNone(await switch("u1", "private"))
            self.assertEqual(list(hub.data["albums"]), ["acc:a1:1"])
        asyncio.run(go())


if __name__ == "__main__":
    unittest.main()
