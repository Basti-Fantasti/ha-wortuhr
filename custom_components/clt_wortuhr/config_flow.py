"""Placeholder, filled in a later task."""

from homeassistant.config_entries import ConfigFlow

from .const import DOMAIN


class CltConfigFlow(ConfigFlow, domain=DOMAIN):
    """Config flow for CLT clocks."""

    VERSION = 1
