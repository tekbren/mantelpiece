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

    def test_the_shared_space_is_read_folder_by_folder(self):
        nas = synology.Synology(None, "https://nas", "u", "p")
        tree = {None: [{"id": 2}], "2": [{"id": 3}], "3": []}
        asked = []

        async def fake(params, limit):
            asked.append(params)
            if params["api"] == "SYNO.FotoTeam.Browse.Folder":
                return tree[params.get("id")]
            self.assertEqual(params["api"], "SYNO.FotoTeam.Browse.Item")
            if params["folder_id"] == "2":     # only on the way to the folder that is allowed
                raise synology.SynologyError(801)
            return [{"id": 7, "type": "photo", "time": 5, "additional": {"thumbnail": {"unit_id": 7, "cache_key": "7_1"}}}]

        nas._all = fake
        self.assertEqual(asyncio.run(nas.photos(shared=True)), [((7, "7_1"), 5)])
        self.assertTrue(all("folder_id" in p for p in asked if p["api"].endswith("Item")))


class Reply:
    def __init__(self, status=200, body=None, kind="application/json", data=b""):
        self.status, self.body, self.headers, self.data = status, body, {"Content-Type": kind}, data
        self.content = self

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        return False

    def release(self):
        pass

    async def json(self, content_type=None):
        return self.body

    async def iter_chunked(self, size):
        yield self.data


class Wire(unittest.TestCase):
    def nas(self, *replies):
        self.sent, queue = [], list(replies)
        test = self

        class Session:
            async def post(self, url, data=None, allow_redirects=True, headers=None):
                test.sent.append((url, data, allow_redirects))
                return queue.pop(0)

        return synology.Synology(Session(), "https://nas.example", "u", "p")

    def signed_in(self):
        return Reply(body={"success": True, "data": {"sid": "s", "synotoken": "t"}})

    def test_nothing_secret_is_in_an_address_and_redirects_are_not_followed(self):
        nas = self.nas(self.signed_in(), Reply(body={"success": True, "data": {"list": []}}))
        asyncio.run(nas.photos("secret-phrase"))
        for url, form, follow in self.sent:
            self.assertEqual((url, follow), ("https://nas.example/webapi/entry.cgi", False))
        nas = self.nas(Reply(status=307))
        with self.assertRaises(synology.SynologyError):
            asyncio.run(nas.login())
        self.assertEqual(len(self.sent), 1)

    def test_only_a_sign_in_can_be_refused(self):
        nas = self.nas(Reply(body={"success": False, "error": {"code": 400}}))
        with self.assertRaises(synology.SignInRefused):
            asyncio.run(nas.login())
        for reply in (Reply(status=403), Reply(body={"success": False, "error": {"code": 404}})):
            nas = self.nas(self.signed_in(), reply)
            with self.assertRaises(synology.SynologyError) as raised:
                asyncio.run(nas.image(None, (1, "k")) if reply.status == 403 else nas.albums())
            self.assertNotIsInstance(raised.exception, synology.SignInRefused)

    def test_only_ordinary_pictures_come_back(self):
        nas = self.nas(self.signed_in(), Reply(kind="image/svg+xml", data=b"<svg/>"))
        with self.assertRaises(synology.SynologyError):
            asyncio.run(nas.image(None, (1, "k")))
        nas = self.nas(self.signed_in(), Reply(kind="image/jpeg", data=b"x"))
        self.assertEqual(asyncio.run(nas.image(None, (1, "k"))), (b"x", "image/jpeg"))


if __name__ == "__main__":
    unittest.main()
