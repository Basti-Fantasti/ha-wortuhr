"""Serve and register the dashboard card bundle."""

from __future__ import annotations

import hashlib
import logging
from pathlib import Path

from homeassistant.core import HomeAssistant

from .const import DOMAIN, FRONTEND_FILE, FRONTEND_URL

_LOGGER = logging.getLogger(__name__)

BUNDLE_PATH = Path(__file__).parent / "www" / FRONTEND_FILE
DATA_FRONTEND_REGISTERED = f"{DOMAIN}_frontend_registered"


def _bundle_hash(path: Path) -> str | None:
    """Return a short content hash of the bundle, None if it cannot be read."""
    try:
        return hashlib.sha256(path.read_bytes()).hexdigest()[:8]
    except OSError:
        return None


async def async_register_frontend(hass: HomeAssistant) -> None:
    """Serve www/ and add the bundle to every dashboard, once per HA run.

    The content hash in the URL makes browsers load a changed bundle despite
    the long cache headers. Without http or frontend, or without the bundle,
    the integration still works; only the cards are missing.
    """
    if hass.data.get(DATA_FRONTEND_REGISTERED):
        return
    if getattr(hass, "http", None) is None or "frontend" not in hass.config.components:
        _LOGGER.debug("Frontend not loaded, dashboard cards are not registered")
        return
    version = await hass.async_add_executor_job(_bundle_hash, BUNDLE_PATH)
    if version is None:
        _LOGGER.warning("Card bundle %s is missing, dashboard cards are not available", BUNDLE_PATH)
        return
    hass.data[DATA_FRONTEND_REGISTERED] = True

    from homeassistant.components.frontend import add_extra_js_url
    from homeassistant.components.http import StaticPathConfig

    await hass.http.async_register_static_paths([StaticPathConfig(FRONTEND_URL, str(BUNDLE_PATH), True)])
    add_extra_js_url(hass, f"{FRONTEND_URL}?v={version}")
