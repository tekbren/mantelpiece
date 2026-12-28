import importlib.util
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location("rules", Path(__file__).parents[1] / "custom_components/mantelpiece/rules.py")
rules = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rules)


def house():
    d = rules.empty()
    rules.set_screen(d, "fridge", "Fridge", None)
    rules.set_screen(d, "room", "Alex's room", "alex")
    rules.sync(d, {"1": {"name": "Alex", "passphrase": "a"}, "2": {"name": "Jo", "passphrase": "j"}})
    rules.set_owner(d, "1", "alex")
    rules.set_owner(d, "2", "jo")
    return d


class Rules(unittest.TestCase):
    def test_new_album_shows_nowhere(self):
        d = house()
        self.assertEqual(rules.visible(d, "fridge"), [])
        self.assertEqual(rules.visible(d, "room"), [])

    def test_only_the_owner_chooses(self):
        d = house()
        with self.assertRaises(PermissionError):
            rules.set_shown(d, "jo", "1", ["fridge"])
        rules.set_shown(d, "alex", "1", ["fridge", "room", "nosuch"])
        self.assertEqual(d["albums"]["1"]["screens"], ["fridge", "room"])

    def test_personal_screen_takes_only_its_owner(self):
        d = house()
        rules.set_shown(d, "jo", "2", ["fridge", "room"])
        self.assertEqual(rules.visible(d, "room"), [])
        d["albums"]["2"]["screens"].append("room")          # even if the store were wrong
        self.assertFalse(rules.allowed(d, "room", "2"))

    def test_someone_who_is_not_a_screen_sees_nothing(self):
        d = house()
        rules.set_shown(d, "alex", "1", ["fridge"])
        self.assertEqual(rules.visible(d, "jo"), [])

    def test_ticks_do_not_survive_changes(self):
        d = house()
        rules.set_shown(d, "alex", "1", ["fridge", "room"])
        rules.set_screen(d, "room", "Jo's room", "jo")
        self.assertEqual(d["albums"]["1"]["screens"], ["fridge"])
        rules.set_owner(d, "1", "jo")
        self.assertEqual(d["albums"]["1"]["screens"], [])

    def test_unshared_album_disappears_and_kept_ticks_stay(self):
        d = house()
        rules.set_shown(d, "alex", "1", ["fridge"])
        rules.sync(d, {"1": {"name": "Alex", "passphrase": "new"}})
        self.assertEqual(rules.visible(d, "fridge"), ["1"])
        self.assertNotIn("2", d["albums"])


class Look(unittest.TestCase):
    def test_only_known_settings_within_their_limits(self):
        got = rules.look({"shape": "circle", "size": "huge", "every": 0, "crop": 250, "columns": 2.7, "ocd": 0,
                          "weather_entity": "light.x", "min_size": 90, "max_size": 50, "url": "x", "gap": float("nan")})
        self.assertEqual(got, {"shape": "circle", "every": 2, "crop": 100, "columns": 2, "ocd": False, "min_size": 50, "max_size": 50})

    def test_look_survives_a_change_of_owner(self):
        data = rules.empty()
        rules.set_screen(data, "s", "Fridge", None)
        data["screens"]["s"]["look"] = {"crop": 0}
        rules.set_screen(data, "s", "Kitchen", "u")
        self.assertEqual(data["screens"]["s"], {"name": "Kitchen", "owner": "u", "look": {"crop": 0}})
    def test_a_display_starts_by_itself_only_when_it_has_something_to_show(self):
        data = rules.empty()
        rules.set_screen(data, "s", "Fridge", None)
        self.assertEqual(rules.idle_minutes(data, "s"), 0)                     # nothing ticked: it would go black
        data["albums"]["dir:1"] = {"owner": "p", "screens": ["s"]}
        self.assertEqual(rules.idle_minutes(data, "s"), rules.IDLE_MINUTES)
        data["screens"]["s"]["look"] = rules.look({"idle": 0})
        self.assertEqual(rules.idle_minutes(data, "s"), 0)
        data["screens"]["s"]["look"] = rules.look({"idle": 999})
        self.assertEqual(rules.idle_minutes(data, "s"), 120)
        self.assertEqual(rules.idle_minutes(data, "p"), 0)                     # a person is not a display


if __name__ == "__main__":
    unittest.main()
