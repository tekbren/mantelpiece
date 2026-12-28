"""Connector: albums that other people shared with one Synology "screens" account.

Call shapes follow the MIT project eyalgal/album_slideshow. NOT YET RUN against a real DSM.
Everything goes in a POST body: no password, session or album pass-phrase is ever part of an address.
The session given to Synology() must not keep cookies.
"""
import json

SESSION_GONE = {105, 106, 107, 119}
REFUSED = {400, 401, 402, 403, 404, 406, 407, 408, 409, 410}     # the sign-in itself was turned down
PICTURES = {"image/jpeg", "image/png", "image/webp", "image/gif"}
MAX_PICTURE = 40 * 1024 * 1024
MAX_ITEMS = 50000
MAX_FOLDERS = 3000


class SynologyError(Exception):
    def __init__(self, code):
        super().__init__(f"Synology error {code}")
        self.code = code


class SignInRefused(SynologyError):
    """The server turned the sign-in down. Only login() raises this: the same numbers mean other things elsewhere."""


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
        body = await self._json(form)
        if not body.get("success"):
            code = body.get("error", {}).get("code")
            raise (SignInRefused if code in REFUSED else SynologyError)(code)
        data = body["data"]
        self._sid, self._token = data["sid"], data.get("synotoken") or data.get("syno_token")
        self.device_id = data.get("device_id") or data.get("did") or self.device_id

    async def _post(self, form, **more):
        # no redirects: a redirect would send the password or session somewhere nobody approved
        response = await self._http.post(self._url, data=form, allow_redirects=False, **more)
        if 300 <= response.status < 400:
            response.release()
            raise SynologyError("redirect")
        return response

    async def _json(self, form, **more):
        async with await self._post(form, **more) as r:
            return await r.json(content_type=None)

    async def logout(self):
        if self._sid:
            await self._json({"api": "SYNO.API.Auth", "version": "7", "method": "logout"}, headers=self._headers())
            self._sid = self._token = None

    def _headers(self):
        return {"Cookie": f"id={self._sid}"} | ({"X-SYNO-TOKEN": self._token} if self._token else {})

    async def _call(self, params, retry=True):
        if not self._sid:
            await self.login()
        body = await self._json(params, headers=self._headers())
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
            if len(page) < limit or len(out) >= MAX_ITEMS:
                return out

    async def albums(self):
        """{key: {"name", "passphrase"}} for every album shared with this account."""
        found = await self._all({"api": "SYNO.Foto.Sharing.Misc", "version": "2",
                                 "method": "list_shared_with_me_album"}, 100)
        return {str(a["id"]): {"name": a.get("name", str(a["id"])), "passphrase": a["passphrase"]}
                for a in found if a.get("id") is not None and a.get("passphrase")}

    async def own_albums(self):
        """{key: {"name", "album_id"}} for the albums this account made itself (not ones shared with it)."""
        found = await self._all({"api": "SYNO.Foto.Browse.Album", "version": "1", "method": "list"}, 100)
        return {str(a["id"]): {"name": a.get("name", str(a["id"])), "album_id": a["id"]} for a in found if a.get("id") is not None}

    async def _folders(self, parent=None):
        which = {} if parent is None else {"id": str(parent)}
        return await self._all({"api": "SYNO.FotoTeam.Browse.Folder", "version": "1", "method": "list"} | which, 500)

    async def check_shared(self):
        """Raises SynologyError if the account cannot use the Shared Space."""
        await self._folders()

    async def _items(self, which, space="Foto"):
        return await self._all({"api": f"SYNO.{space}.Browse.Item", "version": "1", "method": "list",
                                 "additional": json.dumps(["thumbnail"])} | which, 1000)

    async def _shared_items(self):
        """Folder by folder: an account that does not manage the Shared Space may not ask for all of it at once."""
        items, waiting, done, refused = [], [f["id"] for f in await self._folders()], set(), None
        while waiting and len(done) < MAX_FOLDERS and len(items) < MAX_ITEMS:
            folder = waiting.pop(0)
            if folder in done:
                continue
            done.add(folder)
            # a folder on the way to an allowed one can be listed but not read, so each call may fail by itself
            try:
                items += await self._items({"folder_id": str(folder)}, "FotoTeam")
            except SignInRefused:
                raise
            except SynologyError as err:
                refused = err
            try:
                waiting += [f["id"] for f in await self._folders(folder)]
            except SignInRefused:
                raise
            except SynologyError as err:
                refused = err
        if refused and not items:
            raise refused
        return items

    async def photos(self, passphrase=None, album_id=None, shared=False):
        """The photos of one album, or with shared=True everything this account may see in the Shared Space."""
        if shared:
            items = await self._shared_items()
        else:
            items = await self._items({"passphrase": passphrase} if passphrase else {"album_id": str(album_id)})
        out = []
        for item in items[:MAX_ITEMS]:
            thumb = (item.get("additional") or {}).get("thumbnail") or {}
            if item.get("type") in ("photo", "live", "live_photo") and thumb.get("cache_key"):
                out.append(((thumb.get("unit_id", item["id"]), thumb["cache_key"]), item.get("time", 0)))     # (reference, taken)
        return out

    async def image(self, passphrase, photo, shared=False):
        unit, key = photo
        if not self._sid:
            await self.login()
        params = {"api": f"SYNO.{'FotoTeam' if shared else 'Foto'}.Thumbnail", "version": "2", "method": "get", "id": str(unit),
                  "cache_key": json.dumps(str(key)), "type": json.dumps("unit"), "size": json.dumps("xl")}
        if passphrase:
            params["passphrase"] = passphrase
        async with await self._post(params, headers=self._headers()) as r:
            kind = r.headers.get("Content-Type", "").split(";")[0].strip().lower()
            if r.status != 200 or kind not in PICTURES:
                self._sid = None
                raise SynologyError(r.status)
            body = bytearray()
            async for chunk in r.content.iter_chunked(65536):
                body += chunk
                if len(body) > MAX_PICTURE:
                    raise SynologyError("too large")
            return bytes(body), kind
