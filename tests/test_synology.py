import asyncio
import importlib.util
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location("synology", Path(__file__).parents[1] / "custom_components/mantelpiece/synology.py")
synology = importlib.util.module_from_spec(spec)
spec.loader.exec_module(synology)


class Listing(unittest.TestCase):
    def test_albums_and_photos_have_the_shape_the_integration_expects(self):
        nas = synology.Synology(None, "http://nas.example", "u", "p")

        async def fake(params, limit):
            if params["method"] == "list_shared_with_me_album":
                return [{"id": 7, "name": "Holiday", "passphrase": "abc"}, {"id": 8}]
            thumb = {"thumbnail": {"unit_id": 5, "cache_key": "5_1"}}
            return [{"id": 1, "type": "photo", "time": 100, "additional": thumb}, {"id": 2, "type": "video", "additional": thumb}]

        nas._all = fake
        self.assertEqual(asyncio.run(nas.albums()), {"7": {"name": "Holiday", "passphrase": "abc"}})
        self.assertEqual(asyncio.run(nas.photos("abc")), [((5, "5_1"), 100)])


if __name__ == "__main__":
    unittest.main()
