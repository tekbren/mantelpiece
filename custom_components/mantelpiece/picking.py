"""Which photo next. Pure functions, no Home Assistant imports.

items: [(photo_id, taken_unix_time, album_key)], in any order. seen: set of ids already shown (only ids are kept).
"""
import random
from datetime import datetime

ORDERS = ("random", "ordered", "weighted")
WEIGHTS = ("newest", "on_this_day", "albums_equal")


def defaults():
    return {"order": "random", "weight": "newest", "no_repeat": False}


def _weights(items, weight, now):
    if weight == "albums_equal":
        size = {}
        for _, _, album in items:
            size[album] = size.get(album, 0) + 1
        return [1 / size[album] for _, _, album in items]
    if weight == "on_this_day":
        today = datetime.fromtimestamp(now).timetuple().tm_yday
        near = lambda t: min(abs(datetime.fromtimestamp(t).timetuple().tm_yday - today), 366 - abs(datetime.fromtimestamp(t).timetuple().tm_yday - today))
        return [20 if t and near(t) <= 3 else 1 for _, t, _ in items]
    return [1 / (1 + max(0, now - t) / (180 * 86400)) for _, t, _ in items]     # newest: half as likely after six months


def pick(items, play, seen, last, now, rng=random):
    """Returns (photo_id, seen). `last` is the previous photo's (time, id) for ordered play."""
    if not items:
        return None, seen
    if play["order"] == "ordered":
        ordered = sorted(items, key=lambda i: (i[1], i[0]))
        after = [i for i in ordered if last is None or (i[1], i[0]) > tuple(last)]
        return (after or ordered)[0][0], seen
    pool = items
    if play["no_repeat"]:
        pool = [i for i in items if i[0] not in seen]
        if not pool:                                  # everything has been shown: start a new round
            seen, pool = seen - {i[0] for i in items}, items
    if play["order"] == "weighted":
        found = rng.choices(pool, weights=_weights(pool, play["weight"], now))[0][0]
    else:
        found = rng.choice(pool)[0]
    if play["no_repeat"]:
        seen = seen | {found}
    return found, seen
