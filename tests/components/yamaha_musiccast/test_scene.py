"""Test the MusicCast scenes."""

from unittest.mock import MagicMock, patch

from aiomusiccast.features import ZoneFeature
import pytest
from pytest_homeassistant.common import MockConfigEntry, snapshot_platform
from syrupy.assertion import SnapshotAssertion

from homeassistant.components.scene import DOMAIN as SCENE_DOMAIN, SceneService
from homeassistant.const import Platform, TargetKey
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er

from .conftest import TEST_ZONE


@pytest.fixture(autouse=True)
async def setup_scenes(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    mock_musiccast_device: MagicMock,
) -> None:
    """Set up the scene platform with a sub-zone that has two scenes."""
    zone = mock_musiccast_device.data.zones[TEST_ZONE]
    zone.features |= ZoneFeature.SCENE
    zone.scene_num = 2
    mock_config_entry.add_to_hass(hass)
    with patch("homeassistant.components.yamaha_musiccast.PLATFORMS", [Platform.SCENE]):
        assert await hass.config_entries.async_setup(mock_config_entry.entry_id)
        await hass.async_block_till_done()


async def test_entities(
    hass: HomeAssistant,
    entity_registry: er.EntityRegistry,
    snapshot: SnapshotAssertion,
    mock_config_entry: MockConfigEntry,
) -> None:
    """Test only the zone with scenes has scene entities."""
    await snapshot_platform(hass, entity_registry, snapshot, mock_config_entry.entry_id)


async def test_activate(hass: HomeAssistant, mock_musiccast_device: MagicMock) -> None:
    """Test activating a scene recalls it on its zone."""
    await hass.services.async_call(
        SCENE_DOMAIN,
        SceneService.TURN_ON,
        {TargetKey.ENTITY_ID: "scene.zone_2_scene_2"},
        blocking=True,
    )

    mock_musiccast_device.recall_scene.assert_awaited_once_with(TEST_ZONE, 2)
