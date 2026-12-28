"""Settings > Devices & services > Mantelpiece > Configure: the displays and the photo servers, for administrators.

Changes are made to the running integration straight away; nothing here reloads it."""
import uuid

import voluptuous as vol
from homeassistant import config_entries
from homeassistant.data_entry_flow import section
from homeassistant.helpers import selector

from . import picking, rules

DOMAIN = "mantelpiece"
DEFAULTS = {"ocd": False, "shape": "portrait", "size": "hd", "every": 5, "fade": 2, "hold": 14, "crop": 100, "columns": 0, "rows": 0,
            "gap": 6, "max": 0, "mess": 50, "min_size": 40, "max_size": 70, "show_clock": True, "show_weather": True, "idle": rules.IDLE_MINUTES}
EVERYONE = "everyone"


def choice(options):
    return selector.SelectSelector(selector.SelectSelectorConfig(options=[{"value": v, "label": label} for v, label in options], mode="dropdown"))


def number(key, unit=None, mode="box"):
    low, high = rules.LOOK_NUMBERS[key]
    extra = {"unit_of_measurement": unit} if unit else {}
    return selector.NumberSelector(selector.NumberSelectorConfig(min=low, max=high, step=1, mode=mode, **extra))


class MantelpieceOptions(config_entries.OptionsFlow):
    screen = None

    @property
    def hub(self):
        return self.hass.data[DOMAIN]

    def done(self):
        return self.async_create_entry(data=dict(self.config_entry.options))

    async def users(self):
        return {u.id: u.name or "Unnamed user" for u in await self.hass.auth.async_get_users() if not u.system_generated}

    async def async_step_init(self, user_input=None):
        if DOMAIN not in self.hass.data:
            return self.async_abort(reason="not_loaded")
        screens = self.hub.data["screens"]
        menu = (["display"] if screens else []) + ["add_display"] + (["remove_display"] if screens else []) + ["add_server"]
        if self.hub.data["servers"]:
            menu.append("remove_server")
        return self.async_show_menu(step_id="init", menu_options=menu)

    async def async_step_display(self, user_input=None):
        screens = self.hub.data["screens"]
        if user_input and user_input["display"] in screens:
            self.screen = user_input["display"]
            return await self.async_step_settings()
        return self.async_show_form(step_id="display", data_schema=vol.Schema(
            {vol.Required("display"): choice([(i, s["name"]) for i, s in screens.items()])}))

    async def async_step_add_display(self, user_input=None):
        screens, errors = self.hub.data["screens"], {}
        free = {i: n for i, n in (await self.users()).items() if i not in screens}
        if user_input and user_input["user"] in free:
            user = user_input["user"]
            if any(a["user"] == user for a in self.hub.data["accounts"].values()):
                errors["base"] = "has_accounts"
            else:
                rules.set_screen(self.hub.data, user, user_input.get("name", "").strip() or free[user], None)
                await self.hub.save()
                self.screen = user
                return await self.async_step_settings()
        if not free:
            return self.async_abort(reason="no_users")
        return self.async_show_form(step_id="add_display", errors=errors, data_schema=vol.Schema(
            {vol.Required("user"): choice(list(free.items())), vol.Optional("name", default=""): str}))

    async def async_step_settings(self, user_input=None):
        screen = self.hub.data["screens"].get(self.screen)
        if screen is None:
            return self.async_abort(reason="gone")
        users = await self.users()
        if user_input is not None:
            flat = {}
            for key, value in user_input.items():     # the folded groups arrive as dictionaries
                flat |= value if isinstance(value, dict) else {key: value}
            if "style" in flat:
                flat["ocd"] = flat.pop("style") == "tiles"
            user_input = flat
            owner = user_input.get("owner", EVERYONE)
            owner = owner if owner in users else None
            rules.set_screen(self.hub.data, self.screen, user_input.get("name", "").strip() or screen["name"], owner)
            screen = self.hub.data["screens"][self.screen]
            screen["look"] = rules.look(user_input)
            screen["play"] = {k: user_input.get(k, v) for k, v in picking.defaults().items()}
            await self.hub.save()
            return self.done()
        look = DEFAULTS | screen.get("look", {})
        play = picking.defaults() | screen.get("play", {})

        def field(key, value, kind):
            return (vol.Required(key, default=value), kind)

        def group(key, fields):
            return (vol.Required(key), section(vol.Schema(dict(fields)), {"collapsed": True}))

        fields = [
            field("name", screen["name"], str),
            field("owner", screen["owner"] or EVERYONE, choice([(EVERYONE, "Everyone's")] + [(i, f"Only {n}'s") for i, n in users.items()])),
            field("style", "tiles" if look["ocd"] else "pile", choice([("pile", "Loose pile, fading in and out"), ("tiles", "Tidy tiles (OCD mode)")])),
            field("idle", look["idle"], number("idle", "min")),
            field("every", look["every"], number("every", "s")),
            field("show_clock", look["show_clock"], selector.BooleanSelector()),
            field("show_weather", look["show_weather"], selector.BooleanSelector()),
            (vol.Optional("weather_entity", description={"suggested_value": look.get("weather_entity")}),
             selector.EntitySelector(selector.EntitySelectorConfig(domain="weather"))),
            group("picture", [
                field("shape", look["shape"], choice([("portrait", "Portrait"), ("landscape", "Landscape"), ("square", "Square"), ("circle", "Circle")])),
                field("size", look["size"], choice([("tiny", "Tiny"), ("small", "Small"), ("hd", "Full HD"), ("4k", "4K")])),
                field("crop", look["crop"], number("crop", "%", "slider")),
                field("fade", look["fade"], number("fade", "s")),
            ]),
            group("pile", [
                field("hold", look["hold"], number("hold", "s")),
                field("max", look["max"], number("max")),
                field("mess", look["mess"], number("mess", "%", "slider")),
                field("min_size", look["min_size"], number("min_size", "%", "slider")),
                field("max_size", look["max_size"], number("max_size", "%", "slider")),
            ]),
            group("tiles", [
                field("columns", look["columns"], number("columns")),
                field("rows", look["rows"], number("rows")),
                field("gap", look["gap"], number("gap", "px")),
            ]),
            group("order_of_photos", [
                field("order", play["order"], choice([("random", "Random"), ("ordered", "Oldest to newest"), ("weighted", "Random, some more often")])),
                field("weight", play["weight"], choice([("newest", "Newer photos"), ("on_this_day", "Around this day in other years"), ("albums_equal", "Every album equally")])),
                field("no_repeat", play["no_repeat"], selector.BooleanSelector()),
            ]),
        ]
        albums = len(rules.visible(self.hub.data, self.screen))
        status = (f"{albums} album{'' if albums == 1 else 's'} turned on for this screen." if albums else
                  "Nothing to show yet: no album is turned on for this screen. Each person turns theirs on under Mantelpiece in the sidebar.")
        return self.async_show_form(step_id="settings", data_schema=vol.Schema(dict(fields)),
                                    description_placeholders={"display": screen["name"], "status": status})

    async def async_step_remove_display(self, user_input=None):
        screens = self.hub.data["screens"]
        if user_input and user_input["display"] in screens:
            rules.set_screen(self.hub.data, user_input["display"], "", None, remove=True)
            await self.hub.save()
            return self.done()
        return self.async_show_form(step_id="remove_display", data_schema=vol.Schema(
            {vol.Required("display"): choice([(i, s["name"]) for i, s in screens.items()])}))

    async def async_step_add_server(self, user_input=None):
        errors = {}
        if user_input:
            try:
                rules.add_server(self.hub.data, uuid.uuid4().hex[:8], user_input.get("name", ""), user_input["url"], user_input["verify_ssl"])
            except ValueError:
                errors["base"] = "invalid_address"
            else:
                await self.hub.save()
                await self.hub.refresh(force=True)
                return self.done()
        return self.async_show_form(step_id="add_server", errors=errors, description_placeholders={"example": "https://nas.local:5001"}, data_schema=vol.Schema(
            {vol.Optional("name", default=""): str, vol.Required("url"): str, vol.Required("verify_ssl", default=True): bool}))

    async def async_step_remove_server(self, user_input=None):
        servers = self.hub.data["servers"]
        if user_input and user_input["server"] in servers:
            if user_input.get("confirm"):
                rules.drop_server(self.hub.data, user_input["server"])
                self.hub.clients.clear()
                await self.hub.save()
                await self.hub.refresh(force=True)
            return self.done()
        accounts = self.hub.data["accounts"].values()
        return self.async_show_form(step_id="remove_server", data_schema=vol.Schema({
            vol.Required("server"): choice([(i, f"{s['name']} ({sum(a['server'] == i for a in accounts)} accounts)") for i, s in servers.items()]),
            vol.Required("confirm", default=False): selector.BooleanSelector()}))
