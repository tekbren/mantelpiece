"""Mantelpiece: each person chooses which screens may show their albums; the server enforces it."""
import asyncio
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
SOURCE_WAIT = 30      # seconds; one unreachable server must not hold up every screen


class Hub:
    """Sources are albums shared with the household account ("syn:<id>"), media folders ("dir:<id>")
    and each person's own albums ("acc:<account>:<id>")."""

    def __init__(self, hass, entry):
        d = entry.data
        self.hass = hass
        self.nas = Synology(async_get_clientsession(hass, d["verify_ssl"]), d["url"], d["username"], d["password"], d.get("device_id")) if d.get("url") else None
        self.store = Store(hass, 1, DOMAIN, private=True)
        self.seen_store = Store(hass, 1, f"{DOMAIN}_shown", private=True)     # photo ids only, for "no repeats"
        self.data, self.seen, self.lists, self.links, self.last = rules.empty(), {}, {}, {}, {}
        self.synced, self.down, self.clients = 0, set(), {}

    async def load(self):
        self.data = await self.store.async_load() or rules.empty()
        for part, value in rules.empty().items():
            self.data.setdefault(part, value)
        self.seen = {k: set(v) for k, v in (await self.seen_store.async_load() or {}).items()}

    async def save(self):
        await self.store.async_save(self.data)

    def client(self, ident):
        if ident not in self.clients:
            account = self.data["accounts"][ident]
            server = self.data["servers"][account["server"]]
            self.clients[ident] = Synology(async_get_clientsession(self.hass, server["verify_ssl"]), server["url"],
                                           account["username"], account["password"], account.get("device_id"))
        return self.clients[ident]

    def known(self, prefix):
        return {k: v for k, v in self.data["albums"].items() if rules.source(k) == prefix}

    async def refresh(self, force=False):
        if not force and time.monotonic() - self.synced <= LIST_AGE:
            return
        found = {f"dir:{i}": {"name": f["name"], "folder": f["path"]} for i, f in self.data["folders"].items()}
        self.down = set()
        if self.nas:
            try:
                found |= {f"syn:{k}": v for k, v in (await asyncio.wait_for(self.nas.albums(), SOURCE_WAIT)).items()}
            except Exception:  # noqa: BLE001 - keep what we knew, so an outage never wipes anyone's choices
                _LOGGER.debug("Synology not reachable", exc_info=True)
                self.down.add("syn")
                found |= self.known("syn")
        for ident, account in list(self.data["accounts"].items()):
            prefix = f"acc:{ident}"
            try:
                albums = await asyncio.wait_for(self.client(ident).own_albums(), SOURCE_WAIT)
                found |= {f"{prefix}:{k}": {**v, "fixed": account["user"]} for k, v in albums.items()}
            except Exception:  # noqa: BLE001
                _LOGGER.debug("Account %s not reachable", ident, exc_info=True)
                self.down.add(prefix)
                found |= self.known(prefix)
        # an account or server may have been removed while we were asking
        found = {k: v for k, v in found.items() if not k.startswith("acc:") or k.split(":")[1] in self.data["accounts"]}
        rules.sync(self.data, found)
        self.synced, self.lists = time.monotonic(), {}
        await self.save()

    async def _list(self, key):
        """[(reference, taken)] for one source."""
        album = self.data["albums"][key]
        if key.startswith("dir:"):
            return await self.hass.async_add_executor_job(folder.photos, album["folder"])
        if key.startswith("acc:"):
            return await self.client(key.split(":")[1]).photos(album_id=album["album_id"])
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
            if rules.source(key) in self.down:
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
        if key.startswith("acc:"):
            return await self.client(key.split(":")[1]).image(None, ref)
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
    albums = [{"key": k, "name": a["name"], "owner": a["owner"], "screens": a["screens"], "personal": bool(a.get("fixed"))}     # never the passphrase
              for k, a in hub.data["albums"].items() if a["owner"] == me.id or (me.is_admin and not a.get("fixed"))]
    servers = {i: {"name": s["name"], "url": s["url"]} for i, s in hub.data["servers"].items()}
    accounts = [{"id": i, "server": a["server"], "username": a["username"], "down": f"acc:{i}" in hub.down}     # never the password
                for i, a in hub.data["accounts"].items() if a["user"] == me.id]
    users = [{"id": u.id, "name": u.name} for u in await hass.auth.async_get_users() if not u.system_generated] if me.is_admin else []
    connection.send_result(msg["id"], {"me": me.id, "admin": me.is_admin, "screens": hub.data["screens"], "albums": albums, "users": users,
                                       "servers": servers, "accounts": accounts,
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
        try:
            rules.set_owner(hub.data, msg["key"], msg["owner"])
        except PermissionError as err:
            return connection.send_error(msg["id"], "unauthorized", str(err))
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


@websocket_api.websocket_command({vol.Required("type"): "mantelpiece/server", vol.Optional("name", default=""): str,
                                  vol.Optional("url"): str, vol.Optional("verify_ssl", default=True): bool, vol.Optional("remove"): str})
@websocket_api.require_admin
@websocket_api.async_response
async def ws_server(hass, connection, msg):
    """The list of approved sources."""
    hub = hass.data[DOMAIN]
    if msg.get("remove"):
        rules.drop_server(hub.data, msg["remove"])
        hub.clients.clear()
    else:
        try:
            rules.add_server(hub.data, uuid.uuid4().hex[:8], msg["name"], msg.get("url", ""), msg["verify_ssl"])
        except ValueError:
            return connection.send_error(msg["id"], "invalid_address", "Give an address like https://nas.local:5001")
    await hub.save()
    await hub.refresh(force=True)
    connection.send_result(msg["id"])


@websocket_api.websocket_command({vol.Required("type"): "mantelpiece/account", vol.Optional("server"): str, vol.Optional("username"): str,
                                  vol.Optional("password"): str, vol.Optional("otp"): str, vol.Optional("remove"): str})
@websocket_api.async_response
async def ws_account(hass, connection, msg):
    """Your own sign-in to an approved source. Nobody else can add, see or remove it here."""
    hub, me = hass.data[DOMAIN], connection.user
    if ident := msg.get("remove"):
        if hub.data["accounts"].get(ident, {}).get("user") != me.id:
            return connection.send_error(msg["id"], "unauthorized", "not your account")
        rules.drop_account(hub.data, ident)
        hub.clients.pop(ident, None)
    else:
        server = hub.data["servers"].get(msg.get("server"))
        if me.id in hub.data["screens"]:
            return connection.send_error(msg["id"], "unauthorized", "A screen cannot have accounts. Sign in as yourself.")
        if not server or not msg.get("username") or not msg.get("password"):
            return connection.send_error(msg["id"], "invalid_account", "Choose a source and give a user name and password")
        client = Synology(async_get_clientsession(hass, server["verify_ssl"]), server["url"], msg["username"], msg["password"])
        try:
            await asyncio.wait_for(client.login(msg.get("otp") or None), SOURCE_WAIT)
        except Exception:  # noqa: BLE001 - the reason could echo what was typed
            return connection.send_error(msg["id"], "cannot_connect", "Could not sign in. Check the user name, password and two-factor code.")
        same = [i for i, a in hub.data["accounts"].items() if (a["user"], a["server"], a["username"]) == (me.id, msg["server"], msg["username"])]
        ident = same[0] if same else uuid.uuid4().hex[:8]     # signing in again keeps the albums' ticks
        hub.data["accounts"][ident] = {"user": me.id, "server": msg["server"], "username": msg["username"],
                                       "password": msg["password"], "device_id": client.device_id}
        hub.clients[ident] = client
    await hub.save()
    await hub.refresh(force=True)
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
        for command in (ws_next, ws_get, ws_show, ws_owner, ws_screen, ws_folder, ws_play, ws_server, ws_account):
            websocket_api.async_register_command(hass, command)
    await panel_custom.async_register_panel(hass, webcomponent_name="mantelpiece-panel", frontend_url_path="mantelpiece",
                                            module_url="/mantelpiece_static/panel.js?v=2", sidebar_title="Mantelpiece",
                                            sidebar_icon="mdi:image-multiple", require_admin=False, config={})
    return True


async def async_unload_entry(hass, entry):
    frontend.async_remove_panel(hass, "mantelpiece")
    hass.data.pop(DOMAIN, None)
    return True
