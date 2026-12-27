"""Who may see what. Pure functions, no Home Assistant imports, so they can be tested on their own.

data = {"screens": {user_id: {"name": str, "owner": user_id | None}},      owner None = a shared screen
        "albums":  {key: {"name": str, "owner": user_id | None, "screens": [user_id], ...}}}
"""


def empty():
    return {"screens": {}, "albums": {}, "folders": {}}


def allowed(data, screen_id, key):
    screen, album = data["screens"].get(screen_id), data["albums"].get(key)
    if not screen or not album or not album["owner"] or screen_id not in album["screens"]:
        return False
    return screen["owner"] in (None, album["owner"])          # a personal screen shows only its owner's photos


def visible(data, screen_id):
    return [key for key in data["albums"] if allowed(data, screen_id, key)]


def sync(data, found):
    """found = {key: {"name", ...}} from the connector. New ones show nowhere; unshared ones disappear."""
    old = data["albums"]
    data["albums"] = {k: {**v, "owner": old.get(k, {}).get("owner"), "screens": old.get(k, {}).get("screens", [])}
                      for k, v in found.items()}


def set_screen(data, screen_id, name, owner, remove=False):
    if remove:
        data["screens"].pop(screen_id, None)
    else:
        data["screens"][screen_id] = {**data["screens"].get(screen_id, {}), "name": name, "owner": owner}
    for album in data["albums"].values():                     # ticks never outlive a change to the screen
        if screen_id in album["screens"] and (remove or owner not in (None, album["owner"])):
            album["screens"].remove(screen_id)


def set_owner(data, key, owner):
    album = data["albums"][key]
    if album["owner"] != owner:
        album["owner"], album["screens"] = owner, []          # the new owner starts from nothing


def set_shown(data, user_id, key, screen_ids):
    """Only the album's owner chooses where it shows; not even an administrator does it for them."""
    album = data["albums"].get(key)
    if not album or album["owner"] != user_id:
        raise PermissionError("not your album")
    album["screens"] = [s for s in screen_ids
                        if s in data["screens"] and data["screens"][s]["owner"] in (None, user_id)]
