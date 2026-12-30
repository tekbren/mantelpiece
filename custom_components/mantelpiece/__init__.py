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
from homeassistant.auth import EVENT_USER_REMOVED
from homeassistant.components import frontend, panel_custom, websocket_api
from homeassistant.components.http import KEY_HASS, HomeAssistantView, StaticPathConfig
from homeassistant.components.http.auth import async_sign_path
from homeassistant.helpers.storage import Store

from . import folder, picking, rules
from .limit import Limit
from .session import new_session
from .synology import SignInRefused, Synology

DOMAIN = "mantelpiece"
_LOGGER = logging.getLogger(__name__)
LIST_AGE = 600      # seconds a list of photo names is kept in memory; pictures themselves are never kept
LINK_AGE = 60
SAMPLE_AGE = 600      # links for the page's own thumbnails and preview; access is checked again at every request
SAMPLES = 6
SOURCE_WAIT = 30      # seconds; one unreachable server must not hold up every screen
LIST_WAIT = 180       # seconds to list the photos of one large album
MIN_GAP = 30          # seconds; opening the page cannot make Home Assistant ask the servers more often than this


class Hub:
    """Sources are albums shared with the household account ("syn:<id>"), media folders ("dir:<id>")
    and each person's own albums ("acc:<account>:<id>")."""

    def __init__(self, hass, entry):
        d = entry.data
        self.hass, self.sessions = hass, {}
        self.nas = Synology(self.session(d["verify_ssl"]), d["url"], d["username"], d["password"], d.get("device_id")) if d.get("url") else None
        self.identity = f"{d['url']}|{d['username']}" if d.get("url") else ""
        self.refused = False     # the household account's sign-in was turned down
        self.store = Store(hass, 1, DOMAIN, private=True)
        self.seen_store = Store(hass, 1, f"{DOMAIN}_shown", private=True)     # photo ids only, for "no repeats"
        self.data, self.seen, self.lists, self.links, self.last = rules.empty(), {}, {}, {}, {}
        self.synced, self.down, self.clients = 0, set(), {}
        self.closed = False
        self.listing = {}
        self.limit, self.lock = Limit(), None     # the lock is made on first use, inside the event loop

    def session(self, verify_ssl):
        if verify_ssl not in self.sessions:
            self.sessions[verify_ssl] = new_session(self.hass, verify_ssl)
        return self.sessions[verify_ssl]

    async def load(self):
        self.data = await self.store.async_load() or rules.empty()
        for part, value in rules.empty().items():
            self.data.setdefault(part, value)
        self.seen = {k: set(v) for k, v in (await self.seen_store.async_load() or {}).items()}
        rules.household(self.data, self.identity)
        # people deleted while Mantelpiece was not running
        present = {u.id for u in await self.hass.auth.async_get_users()}
        for gone in rules.known_users(self.data) - present:
            rules.drop_user(self.data, gone)
        await self.save()

    async def forget_user(self, user_id):
        for ident, account in self.data["accounts"].items():
            if account["user"] == user_id:
                self.clients.pop(ident, None)
        rules.drop_user(self.data, user_id)
        self.lists = {}
        await self.save()

    async def save(self):
        if not self.closed:
            await self.store.async_save(self.data)

    def shown(self):
        return {k: sorted(v) for k, v in self.seen.items()}

    async def close(self):
        """Write once more (which also cancels a delayed write), then never again."""
        self.closed = True
        await self.store.async_save(self.data)
        await self.seen_store.async_save(self.shown())

    def client(self, ident):
        if ident not in self.clients:
            account = self.data["accounts"][ident]
            server = self.data["servers"][account["server"]]
            self.clients[ident] = Synology(self.session(server["verify_ssl"]), server["url"],
                                           account["username"], account["password"], account.get("device_id"))
        return self.clients[ident]

    def known(self, prefix):
        return {k: v for k, v in self.data["albums"].items() if rules.source(k) == prefix}

    async def signed_in(self, ident, call, wait=SOURCE_WAIT):
        """Run one request for an account. After a refused sign-in it is left alone until its owner signs in again."""
        account = self.data["accounts"][ident] if ident else None
        if (account.get("refused") if account else self.refused):
            raise SignInRefused("refused")
        try:
            return await asyncio.wait_for(call(self.client(ident) if ident else self.nas), wait)
        except SignInRefused:     # retrying a bad password gets Home Assistant blocked by the NAS
            if account:
                account["refused"] = True
                await self.save()
            else:
                self.refused = True
            raise

    async def refresh(self, force=False, max_age=LIST_AGE):
        self.lock = self.lock or asyncio.Lock()
        async with self.lock:
            if force or time.monotonic() - self.synced > max_age:
                await self._refresh()

    async def _refresh(self):
        found = {f"dir:{i}": {"name": f["name"], "folder": f["path"]} for i, f in self.data["folders"].items()}
        self.down = set()
        if self.nas:
            try:
                found |= {f"syn:{k}": v for k, v in (await self.signed_in(None, lambda nas: nas.albums())).items()}
            except Exception:  # noqa: BLE001 - keep what we knew, so an outage never wipes anyone's choices
                _LOGGER.debug("Synology not reachable", exc_info=True)
                self.down.add("syn")
                found |= self.known("syn")
        for ident, account in list(self.data["accounts"].items()):
            prefix = f"acc:{ident}"
            try:
                if account.get("space") == "shared":     # one source: whatever the account may see there
                    await self.signed_in(ident, lambda nas: nas.check_shared())
                    albums = {"shared": {"name": "Shared Space", "shared": True}}
                else:
                    albums = await self.signed_in(ident, lambda nas: nas.albums())     # shared with this account
                    albums |= await self.signed_in(ident, lambda nas: nas.own_albums())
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
            return await self.signed_in(key.split(":")[1], lambda nas: nas.photos(album.get("passphrase"), album.get("album_id"), album.get("shared", False)), LIST_WAIT)
        return await self.signed_in(None, lambda nas: nas.photos(album["passphrase"]), LIST_WAIT)

    async def photos_of(self, key):
        """The list for one source, kept until the next refresh; None while it cannot be had."""
        if rules.source(key) in self.down:
            return None
        async with self.listing.setdefault(key, asyncio.Lock()):
            if key not in self.lists and rules.source(key) not in self.down:
                found = None
                try:
                    found = await self._list(key)
                except Exception as err:  # noqa: BLE001
                    _LOGGER.debug("Source %s not reachable", key, exc_info=True)
                    if isinstance(err, (asyncio.TimeoutError, OSError)) and not key.startswith("dir:"):
                        self.down.add(rules.source(key))
                self.lists[key] = found     # None: failed, not asked again before the next refresh
            return self.lists.get(key)

    def link(self, user_id, key, ref, age, sample=False):
        """A short-lived address for one picture, good only for this user."""
        now = time.monotonic()
        self.links = {t: v for t, v in self.links.items() if v[3] > now}
        token = secrets.token_urlsafe(24)
        self.links[token] = (user_id, key, ref, now + age, sample)
        return async_sign_path(self.hass, f"/api/mantelpiece/photo/{token}", timedelta(seconds=age))

    async def next_photo(self, screen_id):
        """(found or None, sources offline, sources in all) for one screen."""
        await self.refresh()
        keys = rules.visible(self.data, screen_id)
        refs, items, offline = {}, [], 0
        for key in keys:
            found = await self.photos_of(key)
            if found is None:
                offline += 1
                continue
            for ref, taken in found:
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
            if not self.closed:
                self.seen_store.async_delay_save(self.shown, 60)
        return refs[ident][:2], offline, len(keys)

    async def image(self, key, ref):
        album = self.data["albums"][key]
        if key.startswith("dir:"):
            return await self.hass.async_add_executor_job(folder.read, ref, album["folder"])
        if key.startswith("acc:"):
            return await self.signed_in(key.split(":")[1], lambda nas: nas.image(album.get("passphrase"), ref, album.get("shared", False)))
        return await self.signed_in(None, lambda nas: nas.image(album["passphrase"], ref))


class PhotoView(HomeAssistantView):
    url = "/api/mantelpiece/photo/{token}"
    name = "api:mantelpiece:photo"

    async def get(self, request, token):
        hub = request.app[KEY_HASS].data.get(DOMAIN)
        link = hub and hub.links.get(token)
        # same user, still in date, and still allowed: unticking takes effect at once
        user = request["hass_user"]
        if not link or link[0] != user.id or link[3] < time.monotonic() or not (
                rules.may_preview(hub.data, user.id, user.is_admin, link[1]) if link[4] else rules.allowed(hub.data, link[0], link[1])):
            return web.Response(status=404)
        try:
            body, kind = await hub.image(link[1], link[2])
        except Exception:  # noqa: BLE001 - the screen just moves on to another picture
            _LOGGER.debug("Picture not available", exc_info=True)
            return web.Response(status=404)
        return web.Response(body=body, content_type=kind, headers={
            "Cache-Control": "no-store", "X-Content-Type-Options": "nosniff", "Content-Security-Policy": "sandbox; default-src 'none'"})


@websocket_api.websocket_command({vol.Required("type"): "mantelpiece/next"})
@websocket_api.async_response
async def ws_next(hass, connection, msg):
    hub = hass.data[DOMAIN]
    found, offline, total = await hub.next_photo(connection.user.id)
    look = hub.data["screens"].get(connection.user.id, {}).get("look", {})
    if not found:
        return connection.send_result(msg["id"], {"url": None, "down": offline, "total": total, "look": look})
    url = hub.link(connection.user.id, *found, LINK_AGE)
    connection.send_result(msg["id"], {"url": url, "down": offline, "total": total, "look": look})


@websocket_api.websocket_command({vol.Required("type"): "mantelpiece/idle"})
@websocket_api.async_response
async def ws_idle(hass, connection, msg):
    hub = hass.data.get(DOMAIN)
    me = connection.user.id
    connection.send_result(msg["id"], {"minutes": rules.idle_minutes(hub.data, me) if hub else 0, "screen": bool(hub and me in hub.data["screens"])})


@websocket_api.websocket_command({vol.Required("type"): "mantelpiece/get"})
@websocket_api.async_response
async def ws_get(hass, connection, msg):
    hub, me = hass.data[DOMAIN], connection.user
    await hub.refresh(max_age=MIN_GAP)
    albums = [{"key": k, "name": a["name"], "owner": a["owner"], "screens": a["screens"], "personal": bool(a.get("fixed"))}     # never the passphrase
              for k, a in hub.data["albums"].items() if a["owner"] == me.id or (me.is_admin and not a.get("fixed"))]
    screens = {i: {**s, "empty": not rules.visible(hub.data, i)} for i, s in hub.data["screens"].items() if me.is_admin or s["owner"] in (None, me.id)}
    servers = {} if me.id in hub.data["screens"] else {
        i: {"name": s["name"], "url": s["url"], "verify_ssl": s["verify_ssl"],
            **({"count": sum(a["server"] == i for a in hub.data["accounts"].values())} if me.is_admin else {})}
        for i, s in hub.data["servers"].items()}
    accounts = [{"id": i, "server": a["server"], "username": a["username"], "down": f"acc:{i}" in hub.down,
                 "refused": bool(a.get("refused")), "space": a.get("space", "private")}     # never the password
                for i, a in hub.data["accounts"].items() if a["user"] == me.id]
    users = [{"id": u.id, "name": u.name} for u in await hass.auth.async_get_users() if not u.system_generated] if me.is_admin else []
    connection.send_result(msg["id"], {"me": me.id, "admin": me.is_admin, "screens": screens, "albums": albums, "users": users,
                                       "servers": servers, "accounts": accounts,
                                       "folders": hub.data["folders"] if me.is_admin else {}, "defaults": rules.LOOK_DEFAULTS})


@websocket_api.websocket_command({vol.Required("type"): "mantelpiece/sample", vol.Required("key"): str})
@websocket_api.async_response
async def ws_sample(hass, connection, msg):
    """How many photos one album holds, and a few of them, for the page."""
    hub, me, key = hass.data[DOMAIN], connection.user, msg["key"]
    if not rules.may_preview(hub.data, me.id, me.is_admin, key):
        return connection.send_error(msg["id"], "unauthorized", "not your album")
    await hub.refresh()
    found = await hub.photos_of(key) if key in hub.data["albums"] else None
    # things may have changed while the server was answering
    if found is None or not rules.may_preview(hub.data, me.id, me.is_admin, key):
        return connection.send_result(msg["id"], {"total": None, "urls": []})
    newest = sorted(found, key=lambda item: item[1] or 0, reverse=True)[:SAMPLES]
    connection.send_result(msg["id"], {"total": len(found), "urls": [hub.link(me.id, key, ref, SAMPLE_AGE, True) for ref, _ in newest]})


@websocket_api.websocket_command({vol.Required("type"): "mantelpiece/settings", vol.Required("user"): str, vol.Optional("name"): str,
                                  vol.Optional("owner"): vol.Any(str, None), vol.Optional("look"): dict, vol.Optional("play"): dict})
@websocket_api.require_admin
@websocket_api.async_response
async def ws_settings(hass, connection, msg):
    """Change one screen. Only what is sent changes."""
    hub = hass.data[DOMAIN]
    screen = hub.data["screens"].get(msg["user"])
    if not screen:
        return connection.send_error(msg["id"], "unknown_screen", "That screen has been removed")
    play = picking.defaults() | screen.get("play", {}) | {k: v for k, v in msg.get("play", {}).items() if k in picking.defaults()}
    if play["order"] not in picking.ORDERS or play["weight"] not in picking.WEIGHTS or not isinstance(play["no_repeat"], bool):
        return connection.send_error(msg["id"], "invalid_setting", "That order is not known")
    if "name" in msg or "owner" in msg:
        rules.set_screen(hub.data, msg["user"], msg.get("name", "").strip() or screen["name"], msg.get("owner", screen["owner"]))
        screen = hub.data["screens"][msg["user"]]
    if "look" in msg:     # held to the same limits as the Configure form
        screen["look"] = rules.look(rules.LOOK_DEFAULTS | screen.get("look", {}) | msg["look"])
    if "play" in msg:
        screen["play"] = play
    await hub.save()
    connection.send_result(msg["id"])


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
    if not msg["remove"] and (not msg["user"] or not await hass.auth.async_get_user(msg["user"])):
        return connection.send_error(msg["id"], "unknown_user", "Choose the user the screen signs in as")
    if not msg["remove"] and any(a["user"] == msg["user"] for a in hub.data["accounts"].values()):
        return connection.send_error(msg["id"], "has_accounts", "This person has their own accounts. A screen cannot have any: they remove them first.")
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
        client = hub.clients.pop(ident, None)
        rules.drop_account(hub.data, ident)
        if client:
            await _sign_out(client)
    else:
        server = hub.data["servers"].get(msg.get("server"))
        if me.id in hub.data["screens"]:
            return connection.send_error(msg["id"], "unauthorized", "A screen cannot have accounts. Sign in as yourself.")
        if not server or not msg.get("username") or not msg.get("password"):
            return connection.send_error(msg["id"], "invalid_account", "Choose a source and give a user name and password")
        if not hub.limit.start(me.id, msg["server"]):
            return connection.send_error(msg["id"], "too_many", "Too many tries. Wait 15 minutes.")
        client = Synology(hub.session(server["verify_ssl"]), server["url"], msg["username"], msg["password"])
        ok = False
        try:
            await asyncio.wait_for(client.login(msg.get("otp") or None), SOURCE_WAIT)
            ok = True
        except Exception:  # noqa: BLE001 - the reason could echo what was typed
            _LOGGER.warning("A sign-in to an approved source failed for Home Assistant user %s", me.id)
            return connection.send_error(msg["id"], "cannot_connect", "Could not sign in. Check the user name, password and two-factor code.")
        finally:
            hub.limit.finish(me.id, msg["server"], ok)
        # things may have changed while the server was answering
        if not await hass.auth.async_get_user(me.id):
            return connection.send_error(msg["id"], "unauthorized", "no such user")
        if hass.data.get(DOMAIN) is not hub or msg["server"] not in hub.data["servers"] or me.id in hub.data["screens"]:
            return connection.send_error(msg["id"], "invalid_account", "That source is no longer available")
        same = [i for i, a in hub.data["accounts"].items() if (a["user"], a["server"], a["username"]) == (me.id, msg["server"], msg["username"])]
        ident = same[0] if same else uuid.uuid4().hex[:8]     # signing in again keeps the albums' ticks
        hub.data["accounts"][ident] = {"user": me.id, "server": msg["server"], "username": msg["username"],
                                       "password": msg["password"], "device_id": client.device_id,
                                       "space": hub.data["accounts"].get(ident, {}).get("space", "private")}
        hub.clients[ident] = client
    await hub.save()
    await hub.refresh(force=True)
    connection.send_result(msg["id"])


@websocket_api.websocket_command({vol.Required("type"): "mantelpiece/space", vol.Required("account"): str,
                                  vol.Required("space"): vol.In(("private", "shared"))})
@websocket_api.async_response
async def ws_space(hass, connection, msg):
    """Which part of Synology Photos your own account reads: its albums, or the Shared Space."""
    hub, ident = hass.data[DOMAIN], msg["account"]
    if hub.data["accounts"].get(ident, {}).get("user") != connection.user.id:
        return connection.send_error(msg["id"], "unauthorized", "not your account")
    if msg["space"] == "shared":
        try:
            await hub.signed_in(ident, lambda nas: nas.check_shared())
        except Exception as err:  # noqa: BLE001
            code = getattr(err, "code", None)     # only the number: nothing that was typed
            _LOGGER.warning("The Shared Space could not be opened (Synology error %s)", code)
            return connection.send_error(msg["id"], "no_shared_space",
                                         "This account cannot open the Shared Space. Check Synology Photos allows it, then try again."
                                         + (f" (Synology error {code})" if code else ""))
    if ident not in hub.data["accounts"]:
        return connection.send_error(msg["id"], "invalid_account", "That account has been removed")
    hub.data["accounts"][ident]["space"] = msg["space"]
    await hub.save()
    await hub.refresh(force=True)
    connection.send_result(msg["id"])


async def _sign_out(client):
    try:
        await asyncio.wait_for(client.logout(), SOURCE_WAIT)
    except Exception:  # noqa: BLE001 - the stored password is deleted either way
        _LOGGER.debug("Sign-out failed", exc_info=True)


async def async_setup_entry(hass, entry):
    first = f"{DOMAIN}_registered" not in hass.data
    hub = Hub(hass, entry)
    await hub.load()
    hass.data[DOMAIN] = hub

    async def user_removed(event):
        await hub.forget_user(event.data["user_id"])

    entry.async_on_unload(hass.bus.async_listen(EVENT_USER_REMOVED, user_removed))
    if first:
        hass.data[f"{DOMAIN}_registered"] = True
        await hass.http.async_register_static_paths([StaticPathConfig("/mantelpiece_static", str(Path(__file__).parent / "www"), False)])
        frontend.add_extra_js_url(hass, "/mantelpiece_static/mantelpiece-card.js?v=4")
        hass.http.register_view(PhotoView())
        for command in (ws_next, ws_idle, ws_get, ws_sample, ws_settings, ws_show, ws_owner, ws_screen, ws_folder, ws_play, ws_server, ws_account, ws_space):
            websocket_api.async_register_command(hass, command)
    await panel_custom.async_register_panel(hass, webcomponent_name="mantelpiece-panel", frontend_url_path="mantelpiece",
                                            module_url="/mantelpiece_static/panel.js?v=9", sidebar_title="Mantelpiece",
                                            sidebar_icon="mdi:image-multiple", require_admin=False, config={})
    return True


async def async_unload_entry(hass, entry):
    frontend.async_remove_panel(hass, "mantelpiece")
    if hub := hass.data.pop(DOMAIN, None):
        await hub.close()
    return True


async def async_remove_entry(hass, entry):
    """Uninstalling deletes every stored password, tick and history."""
    for name in (DOMAIN, f"{DOMAIN}_shown"):
        await Store(hass, 1, name, private=True).async_remove()
