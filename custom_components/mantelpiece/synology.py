"""Connector: albums that other people shared with one Synology "screens" account.

Call shapes follow the MIT project eyalgal/album_slideshow. NOT YET RUN against a real DSM.
The password goes in a POST body, never in the address.
"""
import json

SESSION_GONE = {105, 106, 107, 119}


class SynologyError(Exception):
    def __init__(self, code):
        super().__init__(f"Synology error {code}")
        self.code = code


class Synology:
    def __init__(self, session, url, username, password, device_id=None):
        self._http, self._url = session, url.rstrip("/") + "/webapi/entry.cgi"
        self._user, self._password, self.device_id = username, password, device_id
        self._sid = self._token = None

    async def login(self, otp=None):
        form = {"api": "SYNO.API.Auth", "version": "7", "method": "login", "account": self._user,
                "passwd": self._password, "format": "sid", "enable_syno_token": "yes"}
        if otp:
            form |= {"otp_code": otp, "enable_device_token": "yes"}
        elif self.device_id:
            form["device_id"] = self.device_id
        async with self._http.post(self._url, data=form) as r:
            body = await r.json(content_type=None)
        if not body.get("success"):
            raise SynologyError(body.get("error", {}).get("code"))
        data = body["data"]
        self._sid, self._token = data["sid"], data.get("synotoken") or data.get("syno_token")
        self.device_id = data.get("device_id") or data.get("did") or self.device_id

    def _headers(self):
        return {"Cookie": f"id={self._sid}"} | ({"X-SYNO-TOKEN": self._token} if self._token else {})

    async def _call(self, params, retry=True):
        if not self._sid:
            await self.login()
        async with self._http.get(self._url, params=params, headers=self._headers()) as r:
            body = await r.json(content_type=None)
        if body.get("success"):
            return body["data"]
        code = body.get("error", {}).get("code")
        if retry and code in SESSION_GONE:
            self._sid = None
            return await self._call(params, retry=False)
        raise SynologyError(code)

    async def _all(self, params, limit):
        out = []
        while True:
            page = (await self._call(params | {"offset": str(len(out)), "limit": str(limit)})).get("list", [])
            out += page
            if len(page) < limit:
                return out

    async def albums(self):
        """{key: {"name", "passphrase"}} for every album shared with this account."""
        found = await self._all({"api": "SYNO.Foto.Sharing.Misc", "version": "2",
                                 "method": "list_shared_with_me_album"}, 100)
        return {str(a["id"]): {"name": a.get("name", str(a["id"])), "passphrase": a["passphrase"]}
                for a in found if a.get("id") is not None and a.get("passphrase")}

    async def photos(self, passphrase):
        items = await self._all({"api": "SYNO.Foto.Browse.Item", "version": "1", "method": "list",
                                 "passphrase": passphrase, "additional": json.dumps(["thumbnail"])}, 1000)
        out = []
        for item in items:
            thumb = (item.get("additional") or {}).get("thumbnail") or {}
            if item.get("type") in ("photo", "live", "live_photo") and thumb.get("cache_key"):
                out.append(((thumb.get("unit_id", item["id"]), thumb["cache_key"]), item.get("time", 0)))     # (reference, taken)
        return out

    async def image(self, passphrase, photo):
        unit, key = photo
        params = {"api": "SYNO.Foto.Thumbnail", "version": "2", "method": "get", "id": str(unit),
                  "cache_key": json.dumps(str(key)), "type": json.dumps("unit"), "size": json.dumps("xl"),
                  "passphrase": passphrase}
        async with self._http.get(self._url, params=params, headers=self._headers()) as r:
            kind = r.headers.get("Content-Type", "")
            if r.status != 200 or not kind.startswith("image/"):
                self._sid = None
                raise SynologyError(r.status)
            return await r.read(), kind
