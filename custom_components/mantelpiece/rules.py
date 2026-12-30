"""Who may see what. Pure functions, no Home Assistant imports, so they can be tested on their own.

data = {"screens": {user_id: {"name": str, "owner": user_id | None}},      owner None = a shared screen
        "albums":  {key: {"name": str, "owner": user_id | None, "screens": [user_id], ...}},
        "servers": {id: {"name", "url", "verify_ssl"}},                            addresses an administrator approved
        "accounts": {id: {"user", "server", "username", "password", "device_id"}}}  one person's own sign-in

An album from someone's own account carries "fixed": that user. It is theirs and cannot be given away.
"""
from urllib.parse import urlsplit


def empty():
    return {"screens": {}, "albums": {}, "folders": {}, "servers": {}, "accounts": {}}


def allowed(data, screen_id, key):
    screen, album = data["screens"].get(screen_id), data["albums"].get(key)
    if not screen or not album or not album["owner"] or screen_id not in album["screens"]:
        return False
    return screen["owner"] in (None, album["owner"])          # a personal screen shows only its owner's photos


def visible(data, screen_id):
    return [key for key in data["albums"] if allowed(data, screen_id, key)]


def sync(data, found):
    """found = {key: {"name", ...}} from the connectors. New ones show nowhere; unshared ones disappear."""
    old = data["albums"]
    data["albums"] = {k: {**v, "owner": v.get("fixed") or old.get(k, {}).get("owner"), "screens": old.get(k, {}).get("screens", [])}
                      for k, v in found.items()}


def set_screen(data, screen_id, name, owner, remove=False):
    if remove:
        data["screens"].pop(screen_id, None)
    else:
        data["screens"][screen_id] = {**data["screens"].get(screen_id, {}), "name": name, "owner": owner}
    for album in data["albums"].values():                     # ticks never outlive a change to the screen
        if screen_id in album["screens"] and (remove or owner not in (None, album["owner"])):
            album["screens"].remove(screen_id)


# how a display draws, set by an administrator. Only what has been set is kept, so the card's own settings still apply to the rest.
LOOK_CHOICES = {"shape": ("portrait", "landscape", "square", "circle"), "size": ("tiny", "small", "hd", "4k")}
LOOK_NUMBERS = {"every": (2, 3600), "fade": (0, 20), "hold": (3, 3600), "max": (0, 12), "min_size": (10, 100), "max_size": (10, 100),
                "mess": (0, 100), "columns": (0, 3), "rows": (0, 3), "gap": (0, 40), "crop": (0, 100), "idle": (0, 120)}
IDLE_MINUTES = 5      # a display starts its photos by itself after this long untouched, unless set otherwise
LOOK_SWITCHES = ("ocd", "show_clock", "show_weather")
# what a screen starts with once an administrator saves anything for it, on the Mantelpiece page or under Configure
LOOK_DEFAULTS = {"ocd": False, "shape": "portrait", "size": "hd", "every": 5, "fade": 2, "hold": 14, "crop": 100, "columns": 0, "rows": 0,
                 "gap": 6, "max": 0, "mess": 50, "min_size": 40, "max_size": 70, "show_clock": True, "show_weather": True, "idle": IDLE_MINUTES}


def may_preview(data, user_id, admin, key):
    """Who may look at an album's pictures on the Mantelpiece page: its owner. An administrator also may while a shared
    folder or household album has no owner, to decide whose it is. Never anyone else's own account."""
    album = data["albums"].get(key)
    if not album or user_id in data["screens"]:
        return False
    return album["owner"] == user_id or bool(admin and not album["owner"] and not album.get("fixed"))


def look(settings):
    """The settings the card may be given, each checked and held to its limits."""
    out = {k: settings[k] for k, allowed_values in LOOK_CHOICES.items() if settings.get(k) in allowed_values}
    for key, (low, high) in LOOK_NUMBERS.items():
        value = settings.get(key)
        if isinstance(value, (int, float)) and value == value:
            out[key] = int(min(high, max(low, value)))
    out |= {k: bool(settings[k]) for k in LOOK_SWITCHES if k in settings}
    entity = settings.get("weather_entity")
    if isinstance(entity, str) and entity.startswith("weather."):
        out["weather_entity"] = entity
    if out.get("min_size", 0) > out.get("max_size", 100):
        out["min_size"] = out["max_size"]
    return out


def idle_minutes(data, screen_id):
    """0 = never. Also never for someone who is not a display, or a display with nothing to show (it would go black)."""
    if screen_id not in data["screens"] or not visible(data, screen_id):
        return 0
    return data["screens"][screen_id].get("look", {}).get("idle", IDLE_MINUTES)


def set_owner(data, key, owner):
    album = data["albums"][key]
    if album.get("fixed"):
        raise PermissionError("this album belongs to the account it came from")
    if album["owner"] != owner:
        album["owner"], album["screens"] = owner, []          # the new owner starts from nothing


def set_shown(data, user_id, key, screen_ids):
    """Only the album's owner chooses where it shows; not even an administrator does it for them."""
    album = data["albums"].get(key)
    if not album or album["owner"] != user_id:
        raise PermissionError("not your album")
    album["screens"] = [s for s in screen_ids
                        if s in data["screens"] and data["screens"][s]["owner"] in (None, user_id)]


def source(key):
    """The connection an album came through: "syn", "dir" or "acc:<account>"."""
    return key.rsplit(":", 1)[0]


def household(data, identity):
    """identity says which NAS and account the household albums come from. Ticks do not carry over to another."""
    if data.get("household") not in (None, identity):
        data["albums"] = {k: v for k, v in data["albums"].items() if source(k) != "syn"}
    data["household"] = identity


def drop_user(data, user_id):
    """Someone was deleted from Home Assistant: their password, albums and screen go with them."""
    for account in [i for i, a in data["accounts"].items() if a["user"] == user_id]:
        drop_account(data, account)
    if user_id in data["screens"]:
        set_screen(data, user_id, "", None, remove=True)
    for album in data["albums"].values():
        if album["owner"] == user_id:
            album["owner"], album["screens"] = None, []


def known_users(data):
    """Everyone the stored data names as holding an account, a screen or an album."""
    return ({a["user"] for a in data["accounts"].values()} | set(data["screens"])
            | {a["owner"] for a in data["albums"].values() if a["owner"]})


def server_address(url):
    """A tidy http(s) address with no sign-in, query or fragment in it, or None."""
    try:
        parts = urlsplit(url.strip())
        parts.port  # noqa: B018 - raises if it is not a number
    except ValueError:
        return None
    if parts.scheme not in ("http", "https") or not parts.hostname or parts.username or parts.password or parts.query or parts.fragment:
        return None
    return f"{parts.scheme}://{parts.netloc}{parts.path}".rstrip("/")


def add_server(data, ident, name, url, verify_ssl):
    address = server_address(url)
    if not address:
        raise ValueError("not an address")
    data["servers"][ident] = {"name": name.strip() or urlsplit(address).hostname, "url": address, "verify_ssl": verify_ssl}


def drop_account(data, ident):
    data["accounts"].pop(ident, None)
    data["albums"] = {k: v for k, v in data["albums"].items() if source(k) != f"acc:{ident}"}


def drop_server(data, ident):
    """Its accounts go with it. There is no editing an address, so a password is never sent somewhere new."""
    data["servers"].pop(ident, None)
    for account in [i for i, a in data["accounts"].items() if a["server"] == ident]:
        drop_account(data, account)
