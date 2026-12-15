"""Diagnostics for CLT clocks."""

from __future__ import annotations

from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.core import HomeAssistant

from . import CltConfigEntry

TO_REDACT = {"address", "unique_id"}


async def async_get_config_entry_diagnostics(hass: HomeAssistant, entry: CltConfigEntry) -> dict[str, Any]:
    """Return diagnostics for one clock."""
    redacted = async_redact_data(
        {"unique_id": entry.unique_id, "data": dict(entry.data), "options": dict(entry.options)},
        TO_REDACT,
    )
    # An unloaded entry (setup failed or not yet retried) has no runtime data.
    device = getattr(entry, "runtime_data", None)
    if device is None:
        return {"entry": redacted, "loaded": False}
    return {
        "entry": redacted,
        "loaded": True,
        "state": device.state.to_dict(),
        "steps": device.steps,
        "keep_connected": device.keep_connected,
        "connected": device.client.connected,
        "rssi": device.rssi,
        "history": [{"time": t, "command": c} for t, c in device.client.history],
    }
