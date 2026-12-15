"""The card bundle must ship with the integration and be served once."""

import hashlib
import logging
from pathlib import Path
import re
from unittest.mock import AsyncMock, MagicMock, patch

from homeassistant.core import HomeAssistant
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.clt_wortuhr import frontend
from custom_components.clt_wortuhr.const import FRONTEND_FILE, FRONTEND_URL

WWW = Path(__file__).parents[2] / "custom_components" / "clt_wortuhr" / "www"


def test_bundle_exists_and_defines_cards() -> None:
    bundle = (WWW / FRONTEND_FILE).read_text(encoding="utf-8")
    assert "clt-wortuhr-remote-card" in bundle
    assert "clt-wortuhr-tile-card" in bundle
    assert "clt-wortuhr-card-editor" in bundle


async def test_setup_without_frontend_does_not_fail(hass: HomeAssistant, setup_entry: MockConfigEntry) -> None:
    assert setup_entry.state.name == "LOADED"
    assert frontend.DATA_FRONTEND_REGISTERED not in hass.data


async def test_setup_registers_frontend(hass: HomeAssistant, fake_clients) -> None:
    with patch("custom_components.clt_wortuhr.async_register_frontend", AsyncMock()) as register:
        from custom_components.clt_wortuhr import async_setup

        assert await async_setup(hass, {})
    register.assert_awaited_once_with(hass)


@pytest.fixture
def http(hass: HomeAssistant) -> MagicMock:
    """Stand-in for the http component, with the frontend marked as loaded."""
    hass.http = MagicMock(async_register_static_paths=AsyncMock())
    hass.config.components.add("frontend")
    return hass.http


async def test_registers_bundle_once_with_content_hash(hass: HomeAssistant, http: MagicMock) -> None:
    with patch("homeassistant.components.frontend.add_extra_js_url") as add_url:
        await frontend.async_register_frontend(hass)
        await frontend.async_register_frontend(hass)

    http.async_register_static_paths.assert_awaited_once()
    (config,) = http.async_register_static_paths.await_args.args[0]
    assert config.url_path == FRONTEND_URL
    assert Path(config.path) == WWW / FRONTEND_FILE
    assert config.cache_headers is True

    add_url.assert_called_once()
    url = add_url.call_args.args[1]
    assert re.fullmatch(r"/clt_wortuhr/clt-wortuhr-cards\.js\?v=[0-9a-f]{8}", url)
    digest = hashlib.sha256((WWW / FRONTEND_FILE).read_bytes()).hexdigest()[:8]
    assert url.endswith(f"?v={digest}")


async def test_missing_bundle_logs_warning(
    hass: HomeAssistant, http: MagicMock, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    with (
        patch.object(frontend, "BUNDLE_PATH", tmp_path / FRONTEND_FILE),
        patch("homeassistant.components.frontend.add_extra_js_url") as add_url,
        caplog.at_level(logging.WARNING),
    ):
        await frontend.async_register_frontend(hass)

    assert "bundle" in caplog.text
    http.async_register_static_paths.assert_not_awaited()
    add_url.assert_not_called()
    assert frontend.DATA_FRONTEND_REGISTERED not in hass.data
