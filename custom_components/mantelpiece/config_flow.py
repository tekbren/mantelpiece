import voluptuous as vol
from homeassistant import config_entries
from homeassistant.core import callback

from . import rules
from .options import MantelpieceOptions
from .session import new_session
from .synology import Synology

# leave the address empty to use folders only
SCHEMA = vol.Schema({vol.Optional("url", default=""): str, vol.Optional("username", default=""): str, vol.Optional("password", default=""): str,
                     vol.Optional("otp"): str, vol.Required("verify_ssl", default=True): bool})


class MantelpieceFlow(config_entries.ConfigFlow, domain="mantelpiece"):
    VERSION = 1

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        return MantelpieceOptions()

    async def async_step_user(self, user_input=None):
        errors = {}
        if user_input is not None and not user_input.get("url"):
            return self.async_create_entry(title="Mantelpiece", data={"verify_ssl": True})
        if user_input and not (address := rules.server_address(user_input["url"])):
            errors["url"] = "invalid_address"
        elif user_input:
            user_input["url"] = address
            nas = Synology(new_session(self.hass, user_input["verify_ssl"]),
                           address, user_input.get("username", ""), user_input.get("password", ""))
            try:
                await nas.login(user_input.pop("otp", None))
            except Exception:  # noqa: BLE001 - the form only needs to say it failed
                errors["base"] = "cannot_connect"
            else:
                return self.async_create_entry(title="Mantelpiece", data=user_input | {"device_id": nas.device_id})
        return self.async_show_form(step_id="user", data_schema=SCHEMA, errors=errors,
                                    description_placeholders={"example": "https://nas.local:5001"})
