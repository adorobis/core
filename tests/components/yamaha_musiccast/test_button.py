"""Test the MusicCast button entities."""

from unittest.mock import MagicMock, patch

from aiomusiccast.features import DeviceFeature
import pytest
from pytest_homeassistant.common import MockConfigEntry, snapshot_platform
from syrupy.assertion import SnapshotAssertion

from homeassistant.components.button import DOMAIN as BUTTON_DOMAIN, ButtonService
from homeassistant.const import Platform, TargetKey
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er


async def _setup(hass: HomeAssistant, config_entry: MockConfigEntry) -> None:
    """Set up the button platform."""
    config_entry.add_to_hass(hass)
    with patch(
        "homeassistant.components.yamaha_musiccast.PLATFORMS", [Platform.BUTTON]
    ):
        assert await hass.config_entries.async_setup(config_entry.entry_id)
        await hass.async_block_till_done()


@pytest.fixture
def button_device(mock_musiccast_device: MagicMock) -> MagicMock:
    """Give the device all features that have a button."""
    mock_musiccast_device.features |= (
        DeviceFeature.SYSTEM_REBOOT | DeviceFeature.NETWORK_REBOOT | DeviceFeature.CD
    )
    return mock_musiccast_device


@pytest.mark.usefixtures("button_device")
async def test_entities(
    hass: HomeAssistant,
    entity_registry: er.EntityRegistry,
    snapshot: SnapshotAssertion,
    mock_config_entry: MockConfigEntry,
) -> None:
    """Test the button entities."""
    await _setup(hass, mock_config_entry)

    await snapshot_platform(hass, entity_registry, snapshot, mock_config_entry.entry_id)


@pytest.mark.usefixtures("mock_musiccast_device")
async def test_no_buttons_without_features(
    hass: HomeAssistant,
    entity_registry: er.EntityRegistry,
    mock_config_entry: MockConfigEntry,
) -> None:
    """Test a device without the features has no buttons."""
    await _setup(hass, mock_config_entry)

    assert not er.async_entries_for_config_entry(
        entity_registry, mock_config_entry.entry_id
    )


@pytest.mark.parametrize(
    ("entity_id", "method"),
    [
        ("button.main_restart", "reboot"),
        ("button.main_restart_network_module", "reboot_network_module"),
        ("button.main_open_close_cd_tray", "cd_toggle_tray"),
    ],
)
async def test_press(
    hass: HomeAssistant,
    button_device: MagicMock,
    mock_config_entry: MockConfigEntry,
    entity_id: str,
    method: str,
) -> None:
    """Test pressing the buttons."""
    await _setup(hass, mock_config_entry)

    await hass.services.async_call(
        BUTTON_DOMAIN,
        ButtonService.PRESS,
        {TargetKey.ENTITY_ID: entity_id},
        blocking=True,
    )

    getattr(button_device, method).assert_awaited_once_with()
