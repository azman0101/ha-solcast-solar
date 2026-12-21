"""Regression coverage for granular calibration resets."""

from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

import pytest

from custom_components import solcast_solar as integration


@pytest.mark.asyncio
@pytest.mark.parametrize(("before", "after"), [(True, True), (True, False), (False, True), (False, False)])
async def test_calibration_reset(tmp_path: Path, before: bool, after: bool) -> None:
    """Only disabling automatic dampening should discard the existing file."""
    path = tmp_path / "solcast-dampening.json"
    path.write_text('{"factor": 0.9}', encoding="utf-8")
    options = {f"damp{i:02}": 1.0 for i in range(24)}
    options.update({integration.AUTO_DAMPEN: before, integration.HARD_LIMIT_API: "100.0", integration.BRK_SITE: False})
    coordinator = Mock()
    coordinator.solcast.entry_options = options
    coordinator.solcast.dampening.get_filename.return_value = str(path)
    coordinator.solcast.set_options = AsyncMock()
    coordinator.solcast.query.recalculate_splines = AsyncMock()
    coordinator.update_integration_listeners = AsyncMock()
    entry = SimpleNamespace(
        entry_id="test",
        runtime_data=SimpleNamespace(coordinator=coordinator),
        options={**options, integration.AUTO_DAMPEN: after, integration.BRK_SITE: True},
    )
    hass = Mock()
    hass.config_entries.async_reload = AsyncMock()
    with (
        patch.object(integration.entry_state, "get", return_value=SimpleNamespace(old_hard_limit="100.0")),
        patch.object(integration, "sync_actuals_api_limit_issue"),
        patch.object(integration, "tasks_cancel", new_callable=AsyncMock),
    ):
        await integration.async_update_options(hass, entry)
    if before and not after:
        assert not path.exists()
    else:
        assert path.read_text(encoding="utf-8") == '{"factor": 0.9}'
    assert hass.config_entries.async_reload.await_count == int(before != after)
