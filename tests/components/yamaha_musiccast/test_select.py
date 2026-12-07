"""Test the MusicCast select entities."""

from unittest.mock import AsyncMock, MagicMock, patch

from aiomusiccast.capabilities import EntityType, OptionSetter
import pytest
from pytest_homeassistant.common import MockConfigEntry, snapshot_platform
from syrupy.assertion import SnapshotAssertion

from homeassistant.components.select import (
    DOMAIN as SELECT_DOMAIN,
    SelectService,
    SelectServiceArgument,
)
from homeassistant.components.yamaha_musiccast.const import DEFAULT_ZONE
from homeassistant.const import Platform, TargetKey
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er

ENTITY_ID = "select.main_speaker_pattern"


@pytest.fixture
def set_speaker_pattern(mock_musiccast_device: MagicMock) -> AsyncMock:
    """Give the device two speaker patterns, as aiomusiccast builds them."""
    setter = AsyncMock()
    mock_musiccast_device.data.capabilities = [
        OptionSetter(
            "SPEAKER_PATTERN",
            "Speaker Pattern",
            EntityType.CONFIG,
            lambda: 2,
            setter,
            {1: "pattern_1", 2: "pattern_2"},
        )
    ]
    return setter


@pytest.fixture
def auro_3d(mock_musiccast_device: MagicMock) -> None:
    """Give the main zone the Auro-3D settings, as aiomusiccast builds them."""
    mock_musiccast_device.data.zones[DEFAULT_ZONE].capabilities = [
        OptionSetter(
            capability_id,
            name,
            EntityType.CONFIG,
            lambda options=options: options[-1],
            AsyncMock(),
            {option: option for option in options},
        )
        for capability_id, name, options in (
            (
                "zone_AURO_3D_LISTENING_MODE",
                "Auro-3D Listening Mode",
                ["prev", "next", "auro_3d", "surround", "native"],
            ),
            (
                "zone_AURO_MATIC_PRESET",
                "Auro-Matic Preset",
                ["prev", "next", "small", "medium", "large", "movie", "speech"],
            ),
        )
    ]


@pytest.fixture
async def init_integration(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    set_speaker_pattern: AsyncMock,
    auro_3d: None,
) -> MockConfigEntry:
    """Set up the integration with only the select platform."""
    mock_config_entry.add_to_hass(hass)
    with patch(
        "homeassistant.components.yamaha_musiccast.PLATFORMS", [Platform.SELECT]
    ):
        assert await hass.config_entries.async_setup(mock_config_entry.entry_id)
        await hass.async_block_till_done()
    return mock_config_entry


async def test_entities(
    hass: HomeAssistant,
    entity_registry: er.EntityRegistry,
    snapshot: SnapshotAssertion,
    init_integration: MockConfigEntry,
) -> None:
    """Test the select entities."""
    await snapshot_platform(hass, entity_registry, snapshot, init_integration.entry_id)


@pytest.mark.usefixtures("init_integration")
async def test_select_speaker_pattern(
    hass: HomeAssistant, set_speaker_pattern: AsyncMock
) -> None:
    """Test selecting a speaker pattern."""
    await hass.services.async_call(
        SELECT_DOMAIN,
        SelectService.SELECT_OPTION,
        {TargetKey.ENTITY_ID: ENTITY_ID, SelectServiceArgument.OPTION: "pattern_1"},
        blocking=True,
    )

    set_speaker_pattern.assert_awaited_once_with(1)
