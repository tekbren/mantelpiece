"""Connector: a folder of pictures under one of Home Assistant's media folders (also where network shares are mounted)."""
import os

KINDS = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".webp": "image/webp", ".gif": "image/gif"}


def inside(path, roots):
    """The real path, if it lies within one of the roots (links are followed first); else None."""
    real = os.path.realpath(path)
    for root in roots:
        base = os.path.realpath(root)
        if real == base or real.startswith(base + os.sep):
            return real
    return None


def photos(folder):
    """[(path, modified_time)]. Hidden and NAS thumbnail folders are skipped; links that leave the folder are ignored."""
    # the stored path is a real one; if it has since become a link, it may lead anywhere
    if not os.path.isdir(folder) or os.path.realpath(folder) != folder:
        raise FileNotFoundError(folder)
    out = []
    for top, dirs, files in os.walk(folder):
        dirs[:] = [d for d in dirs if not d.startswith((".", "@"))]
        for name in files:
            if name.startswith(".") or os.path.splitext(name)[1].lower() not in KINDS:
                continue
            real = inside(os.path.join(top, name), [folder])
            if real:
                out.append((real, int(os.path.getmtime(real))))
    return out


def read(path, folder):
    real = inside(path, [folder])
    if not real or os.path.realpath(folder) != folder:
        raise PermissionError(path)
    with open(real, "rb") as f:
        return f.read(), KINDS[os.path.splitext(real)[1].lower()]
