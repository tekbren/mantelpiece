import importlib.util
import os
import random
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).parents[1] / "custom_components/mantelpiece"


def load(name):
    spec = importlib.util.spec_from_file_location(name, HERE / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


picking, folder = load("picking"), load("folder")
NOW = 1_800_000_000
ITEMS = [("a", NOW - 900 * 86400, "x"), ("b", NOW - 2 * 86400, "x"), ("c", NOW - 86400, "y")]


def play(**more):
    return picking.defaults() | more


class Picking(unittest.TestCase):
    def test_ordered_walks_by_date_and_wraps(self):
        last, got = None, []
        for _ in range(4):
            ident, _ = picking.pick(ITEMS, play(order="ordered"), set(), last, NOW)
            got.append(ident)
            last = next((t, i) for i, t, _ in ITEMS if i == ident)
        self.assertEqual(got, ["a", "b", "c", "a"])

    def test_no_repeat_shows_everything_before_starting_again(self):
        seen, got = set(), []
        for _ in range(6):
            ident, seen = picking.pick(ITEMS, play(no_repeat=True), seen, None, NOW, random.Random(len(got)))
            got.append(ident)
        self.assertEqual(sorted(got[:3]), ["a", "b", "c"])
        self.assertEqual(sorted(got[3:]), ["a", "b", "c"])

    def test_plain_random_keeps_no_record(self):
        self.assertEqual(picking.pick(ITEMS, play(), set(), None, NOW)[1], set())

    def test_weighted_favours_newer(self):
        rng = random.Random(1)
        got = [picking.pick(ITEMS, play(order="weighted"), set(), None, NOW, rng)[0] for _ in range(600)]
        self.assertGreater(got.count("c"), got.count("a") * 2)

    def test_nothing_to_show(self):
        self.assertIsNone(picking.pick([], play(), set(), None, NOW)[0])


class Folder(unittest.TestCase):
    def test_only_pictures_inside_the_folder(self):
        with tempfile.TemporaryDirectory() as top:
            top = os.path.realpath(top)
            album = os.path.join(top, "album")
            os.makedirs(os.path.join(album, "@eaDir"))
            for name in ("album/one.JPG", "album/notes.txt", "album/.hidden.jpg", "album/@eaDir/thumb.jpg", "secret.jpg"):
                Path(top, name).write_bytes(b"x")
            os.symlink(os.path.join(top, "secret.jpg"), os.path.join(album, "link.jpg"))
            self.assertEqual([os.path.basename(p) for p, _ in folder.photos(album)], ["one.JPG"])
            with self.assertRaises(PermissionError):
                folder.read(os.path.join(album, "..", "secret.jpg"), album)
            self.assertIsNone(folder.inside(top, [album]))
            self.assertEqual(folder.read(os.path.join(album, "one.JPG"), album), (b"x", "image/jpeg"))


if __name__ == "__main__":
    unittest.main()
