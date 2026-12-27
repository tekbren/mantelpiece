"""Mantelpiece: each person chooses which screens may show their albums; the server enforces it."""
import logging
import os
import secrets
import time
import uuid
from datetime import timedelta
from pathlib import Path

import voluptuous as vol
from aiohttp import web
from homeassistant.components import frontend, panel_custom, websocket_api
from homeassistant.components.http import KEY_HASS, HomeAssistantView, StaticPathConfig
from homeassistant.components.http.auth import async_sign_path
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.storage import Store

from . import folder, picking, rules
from .synology import Synology

DOMAIN = "mantelpiece"
_LOGGER = logging.getLogger(__name__)
LIST_AGE = 600      # seconds a list of photo names is kept in memory; pictures themselves are never kept
LINK_AGE = 60


class Hub:
    """Sources are Synology shared albums ("syn:<id>") and media folders ("dir:<id>")."""

    def __init__(self, hass, entry):
        d = entry.data
        self.hass = hass
        self.nas = Synology(async_get_clientsession(hass, d["verify_ssl"]), d["url"], d["username"], d["password"], d.get("device_id")) if d.get("url") else None
        self.store = Store(hass, 1, DOMAIN, private=True)
        self.seen_store = Store(hass, 1, f"{DOMAIN}_shown", private=True)     # photo ids only, for "no repeats"
        self.data, self.seen, self.lists, self.links, self.last = rules.empty(), {}, {}, {}, {}
        self.synced, self.down = 0, set()

    async def load(self):
        self.data = await self.store.async_load() or rules.empty()
        self.data.setdefault("folders", {})
        self.seen = {k: set(v) for k, v in (await self.seen_store.async_load() or {}).items()}

    async def save(self):
        await self.store.async_save(self.data)

    async def refresh(self, force=False):
        if not force and time.monotonic() - self.synced <= LIST_AGE:
            return
        found = {f"dir:{i}": {"name": f["name"], "folder": f["path"]} for i, f in self.data["folders"].items()}
        self.down = set()
        if self.nas:
            try:
                found |= {f"syn:{k}": v for k, v in (await self.nas.albums()).items()}
            except Exception:  # noqa: BLE001 - keep what we knew, so an outage never wipes anyone's choices
                _LOGGER.debug("Synology not reachable", exc_info=True)
                self.down.add("synology")
                found |= {k: v for k, v in self.data["albums"].items() if k.startswith("syn:")}
        rules.sync(self.data, found)
        self.synced, self.lists = time.monotonic(), {}
        await self.save()

    async def _list(self, key):
        """[(reference, taken)] for one source."""
        album = self.data["albums"][key]
        if key.startswith("dir:"):
            return await self.hass.async_add_executor_job(folder.photos, album["folder"])
        return await self.nas.photos(album["passphrase"])

    async def next_photo(self, screen_id):
        """(found or None, sources offline, sources in all) for one screen."""
        await self.refresh()
        keys = rules.visible(self.data, screen_id)
        refs, items, offline = {}, [], 0
        for key in keys:
            try:
                if key not in self.lists:
                    self.lists[key] = await self._list(key)
            except Exception:  # noqa: BLE001
                _LOGGER.debug("Source %s not reachable", key, exc_info=True)
                offline += 1
                continue
            if key.startswith("syn:") and "synology" in self.down:
                offline += 1
                continue
            for ref, taken in self.lists[key]:
                ident = f"{key}|{ref if key.startswith('dir:') else ref[0]}"
                refs[ident] = (key, ref, taken)
                items.append((ident, taken, key))
        play = self.data["screens"].get(screen_id, {}).get("play") or picking.defaults()
        seen = self.seen.get(screen_id, set())
        ident, seen_now = picking.pick(items, play, seen, self.last.get(screen_id), time.time())
        if ident is None:
            return None, offline, len(keys)
        self.last[screen_id] = (refs[ident][2], ident)
        if seen_now != seen:
            self.seen[screen_id] = seen_now
            self.seen_store.async_delay_save(lambda: {k: sorted(v) for k, v in self.seen.items()}, 60)
        return refs[ident][:2], offline, len(keys)

    async def image(self, key, ref):
        album = self.data["albums"][key]
        if key.startswith("dir:"):
            return await self.hass.async_add_executor_job(folder.read, ref, album["folder"])
        return await self.nas.image(album["passphrase"], ref)


class PhotoView(HomeAssistantView):
    url = "/api/mantelpiece/photo/{token}"
    name = "api:mantelpiece:photo"

    async def get(self, request, token):
        hub = request.app[KEY_HASS].data.get(DOMAIN)
        link = hub and hub.links.get(token)
        # same user, still in date, and still allowed: unticking takes effect at once
        if not link or link[0] != request["hass_user"].id or link[3] < time.monotonic() or not rules.allowed(hub.data, link[0], link[1]):
            return web.Response(status=404)
        body, kind = await hub.image(link[1], link[2])
        return web.Response(body=body, content_type=kind, headers={"Cache-Control": "no-store"})


@websocket_api.websocket_command({vol.Required("type"): "mantelpiece/next"})
@websocket_api.async_response
async def ws_next(hass, connection, msg):
    hub = hass.data[DOMAIN]
    found, offline, total = await hub.next_photo(connection.user.id)
    if not found:
        return connection.send_result(msg["id"], {"url": None, "down": offline, "total": total})
    now = time.monotonic()
    hub.links = {t: v for t, v in hub.links.items() if v[3] > now}
    token = secrets.token_urlsafe(24)
    hub.links[token] = (connection.user.id, *found, now + LINK_AGE)
    url = async_sign_path(hass, f"/api/mantelpiece/photo/{token}", timedelta(seconds=LINK_AGE))
    connection.send_result(msg["id"], {"url": url, "down": offline, "total": total})


@websocket_api.websocket_command({vol.Required("type"): "mantelpiece/get"})
@websocket_api.async_response
async def ws_get(hass, connection, msg):
    hub, me = hass.data[DOMAIN], connection.user
    await hub.refresh(force=True)
    albums = [{"key": k, "name": a["name"], "owner": a["owner"], "screens": a["screens"]}     # never the passphrase
              for k, a in hub.data["albums"].items() if me.is_admin or a["owner"] == me.id]
    users = [{"id": u.id, "name": u.name} for u in await hass.auth.async_get_users() if not u.system_generated] if me.is_admin else []
    connection.send_result(msg["id"], {"me": me.id, "admin": me.is_admin, "screens": hub.data["screens"], "albums": albums, "users": users,
                                       "folders": hub.data["folders"] if me.is_admin else {}})


@websocket_api.websocket_command({vol.Required("type"): "mantelpiece/folder", vol.Optional("path"): str, vol.Optional("name"): str, vol.Optional("remove"): str})
@websocket_api.require_admin
@websocket_api.async_response
async def ws_folder(hass, connection, msg):
    hub = hass.data[DOMAIN]
    if msg.get("remove"):
        hub.data["folders"].pop(msg["remove"], None)
    else:
        real = await hass.async_add_executor_job(folder.inside, msg.get("path", ""), list(hass.config.media_dirs.values()))
        if not real or not await hass.async_add_executor_job(os.path.isdir, real):
            return connection.send_error(msg["id"], "invalid_folder", "Choose a folder inside a Home Assistant media folder")
        hub.data["folders"][uuid.uuid4().hex[:8]] = {"name": msg.get("name") or os.path.basename(real), "path": real}
    await hub.refresh(force=True)
    connection.send_result(msg["id"])


@websocket_api.websocket_command({vol.Required("type"): "mantelpiece/play", vol.Required("user"): str, vol.Required("order"): vol.In(picking.ORDERS),
                                  vol.Required("weight"): vol.In(picking.WEIGHTS), vol.Required("no_repeat"): bool})
@websocket_api.async_response
async def ws_play(hass, connection, msg):
    hub = hass.data[DOMAIN]
    screen = hub.data["screens"].get(msg["user"])
    if not screen or not (connection.user.is_admin or screen["owner"] == connection.user.id):
        return connection.send_error(msg["id"], "unauthorized", "not your screen")
    screen["play"] = {k: msg[k] for k in ("order", "weight", "no_repeat")}
    await hub.save()
    connection.send_result(msg["id"])


@websocket_api.websocket_command({vol.Required("type"): "mantelpiece/show", vol.Required("key"): str, vol.Required("screens"): [str]})
@websocket_api.async_response
async def ws_show(hass, connection, msg):
    hub = hass.data[DOMAIN]
    try:
        rules.set_shown(hub.data, connection.user.id, msg["key"], msg["screens"])
    except PermissionError as err:
        return connection.send_error(msg["id"], "unauthorized", str(err))
    await hub.save()
    connection.send_result(msg["id"])


@websocket_api.websocket_command({vol.Required("type"): "mantelpiece/owner", vol.Required("key"): str, vol.Required("owner"): vol.Any(str, None)})
@websocket_api.require_admin
@websocket_api.async_response
async def ws_owner(hass, connection, msg):
    hub = hass.data[DOMAIN]
    if msg["key"] in hub.data["albums"]:
        rules.set_owner(hub.data, msg["key"], msg["owner"])
        await hub.save()
    connection.send_result(msg["id"])


@websocket_api.websocket_command({vol.Required("type"): "mantelpiece/screen", vol.Required("user"): str, vol.Optional("name", default=""): str,
                                  vol.Optional("owner", default=None): vol.Any(str, None), vol.Optional("remove", default=False): bool})
@websocket_api.require_admin
@websocket_api.async_response
async def ws_screen(hass, connection, msg):
    hub = hass.data[DOMAIN]
    rules.set_screen(hub.data, msg["user"], msg["name"], msg["owner"], msg["remove"])
    await hub.save()
    connection.send_result(msg["id"])


async def async_setup_entry(hass, entry):
    first = f"{DOMAIN}_registered" not in hass.data
    hub = Hub(hass, entry)
    await hub.load()
    hass.data[DOMAIN] = hub
    if first:
        hass.data[f"{DOMAIN}_registered"] = True
        await hass.http.async_register_static_paths([StaticPathConfig("/mantelpiece_static", str(Path(__file__).parent / "www"), False)])
        frontend.add_extra_js_url(hass, "/mantelpiece_static/mantelpiece-card.js?v=1")
        hass.http.register_view(PhotoView())
        for command in (ws_next, ws_get, ws_show, ws_owner, ws_screen, ws_folder, ws_play):
            websocket_api.async_register_command(hass, command)
    await panel_custom.async_register_panel(hass, webcomponent_name="mantelpiece-panel", frontend_url_path="mantelpiece",
                                            module_url="/mantelpiece_static/panel.js?v=1", sidebar_title="Mantelpiece",
                                            sidebar_icon="mdi:image-multiple", require_admin=False, config={})
    return True


async def async_unload_entry(hass, entry):
    frontend.async_remove_panel(hass, "mantelpiece")
    hass.data.pop(DOMAIN, None)
    return True
