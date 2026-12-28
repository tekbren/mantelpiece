"""The Configure screens, with Home Assistant stood in for."""
import asyncio
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import MagicMock

sys.path.insert(0, str(Path(__file__).parents[1] / "custom_components"))


class Flow:
    def async_show_menu(self, **kw):
        return {"type": "menu", **kw}

    def async_show_form(self, **kw):
        return {"type": "form", **kw}

    def async_create_entry(self, **kw):
        return {"type": "done", **kw}

    def async_abort(self, **kw):
        return {"type": "abort", **kw}


vol = types.SimpleNamespace(Schema=lambda s: s, Required=lambda k, **kw: k, Optional=lambda k, **kw: k)
sys.modules["voluptuous"] = vol
for name in ("aiohttp", "homeassistant", "homeassistant.auth", "homeassistant.components", "homeassistant.components.http",
             "homeassistant.components.http.auth", "homeassistant.helpers", "homeassistant.helpers.storage", "homeassistant.helpers.aiohttp_client"):
    sys.modules.setdefault(name, MagicMock())
sys.modules["homeassistant"].config_entries = types.SimpleNamespace(OptionsFlow=Flow)
sys.modules["homeassistant"].helpers = sys.modules["homeassistant.helpers"]
sys.modules["homeassistant.helpers"].selector = MagicMock()
sys.modules["homeassistant.data_entry_flow"] = types.SimpleNamespace(section=lambda schema, options=None: schema)

# only the two modules under test: the package itself needs a running Home Assistant
package = types.ModuleType("mantelpiece")
package.__path__ = [str(Path(__file__).parents[1] / "custom_components" / "mantelpiece")]
sys.modules["mantelpiece"] = package
from mantelpiece import options, rules  # noqa: E402


class Hub:
    def __init__(self):
        self.data, self.saves, self.clients = rules.empty(), 0, {}

    async def save(self):
        self.saves += 1

    async def refresh(self, force=False):
        pass


class Configure(unittest.TestCase):
    def setUp(self):
        self.hub = Hub()

        async def users():
            return [types.SimpleNamespace(id=i, name=n, system_generated=False) for i, n in (("s", "Fridge"), ("p", "Pat"))]

        self.flow = options.MantelpieceOptions()
        self.flow.hass = types.SimpleNamespace(data={"mantelpiece": self.hub}, auth=types.SimpleNamespace(async_get_users=users))
        self.flow.config_entry = types.SimpleNamespace(options={})

    def run_step(self, name, answer=None):
        return asyncio.run(getattr(self.flow, f"async_step_{name}")(answer))

    def test_add_a_display_then_set_it(self):
        self.assertEqual(self.run_step("init")["menu_options"], ["add_display", "add_server"])
        self.assertEqual(self.run_step("add_display", {"user": "s", "name": ""})["step_id"], "settings")
        self.assertEqual(self.run_step("settings", {"name": "Kitchen", "owner": "everyone", "ocd": False, "crop": 40.0, "no_repeat": True})["type"], "done")
        screen = self.hub.data["screens"]["s"]
        self.assertEqual((screen["name"], screen["owner"], screen["look"]), ("Kitchen", None, {"ocd": False, "crop": 40}))
        self.assertEqual(screen["play"], {"order": "random", "weight": "newest", "no_repeat": True})

    def test_folded_groups_and_the_look_are_read(self):
        self.run_step("add_display", {"user": "s", "name": "Kitchen"})
        self.run_step("settings", {"name": "Kitchen", "owner": "everyone", "style": "tiles", "idle": 0.0,
                                   "picture": {"crop": 40.0}, "tiles": {"gap": 4.0}, "order_of_photos": {"order": "ordered"}})
        screen = self.hub.data["screens"]["s"]
        self.assertEqual(screen["look"], {"ocd": True, "idle": 0, "crop": 40, "gap": 4})
        self.assertEqual(screen["play"]["order"], "ordered")

    def test_the_form_says_when_there_is_nothing_to_show(self):
        self.run_step("add_display", {"user": "s", "name": ""})
        self.assertIn("Nothing to show yet", self.run_step("settings")["description_placeholders"]["status"])
        self.hub.data["albums"]["dir:1"] = {"owner": "p", "screens": ["s"]}
        self.assertEqual(self.run_step("settings")["description_placeholders"]["status"], "1 album turned on for this screen.")

    def test_someone_with_accounts_is_not_made_a_display(self):
        self.hub.data["accounts"]["a"] = {"user": "p"}
        self.assertEqual(self.run_step("add_display", {"user": "p"})["errors"], {"base": "has_accounts"})
        self.assertEqual(self.hub.data["screens"], {})

    def test_removing_a_server_needs_the_tick(self):
        self.run_step("add_server", {"name": "NAS", "url": "https://nas.local:5001", "verify_ssl": True})
        ident = next(iter(self.hub.data["servers"]))
        self.run_step("remove_server", {"server": ident, "confirm": False})
        self.assertIn(ident, self.hub.data["servers"])
        self.run_step("remove_server", {"server": ident, "confirm": True})
        self.assertEqual(self.hub.data["servers"], {})


if __name__ == "__main__":
    unittest.main()
