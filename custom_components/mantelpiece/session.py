"""Web sessions for talking to a Synology server."""
from aiohttp import DummyCookieJar
from homeassistant.helpers.aiohttp_client import async_create_clientsession


def new_session(hass, verify_ssl):
    """A session that stores no cookies, so one person's sign-in can never travel with another's request."""
    return async_create_clientsession(hass, verify_ssl, cookie_jar=DummyCookieJar())
