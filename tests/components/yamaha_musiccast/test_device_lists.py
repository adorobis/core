"""Test browsing and playing the lists a MusicCast device keeps."""

from unittest.mock import AsyncMock, MagicMock, patch

from aiomusiccast import MusicCastConnectionException
from aiomusiccast.features import DeviceFeature
from aiomusiccast.musiccast_data import (
    MusicCastListItem,
    MusicCastPlayQueue,
    MusicCastTunerPreset,
)
import pytest
from pytest_homeassistant.common import MockConfigEntry
from pytest_homeassistant.typing import WebSocketGenerator

from homeassistant.components.media_player import (
    DOMAIN as MEDIA_PLAYER_DOMAIN,
    MediaPlayerService,
    MediaPlayerServiceArgument,
    MediaType,
)
from homeassistant.components.yamaha_musiccast.const import DEFAULT_ZONE
from homeassistant.const import Platform, TargetKey
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError

ENTITY_ID = "media_player.main_musiccast"

TUNER_PRESETS = {
    "fm": [
        MusicCastTunerPreset(num=1, band="fm", number=98400, text="FM One"),
        MusicCastTunerPreset(num=3, band="fm", number=101500, text=""),
    ],
    "dab": [MusicCastTunerPreset(num=2, band="dab", number=4711, text="")],
}


@pytest.fixture
def device(mock_musiccast_device: MagicMock) -> MagicMock:
    """Give the device all lists."""
    device = mock_musiccast_device
    device.features |= (
        DeviceFeature.PLAY_QUEUE | DeviceFeature.MC_PLAYLIST | DeviceFeature.RECENT_INFO
    )
    device.data.zones[DEFAULT_ZONE].power = "on"
    device.data.zones[DEFAULT_ZONE].input_list = ["net_radio", "tuner"]
    device.data.tuner_preset_type = "separate"
    device.tuner_preset_bands = list(TUNER_PRESETS)
    device.get_tuner_presets = AsyncMock(side_effect=TUNER_PRESETS.get)
    tracks = [
        MusicCastListItem(0, "First", thumbnail="http://127.0.0.1/first.png"),
        MusicCastListItem(1, "Second"),
    ]
    device.get_play_queue = AsyncMock(return_value=MusicCastPlayQueue(tracks))
    # The device leaves out unused slots, so indexes can have gaps.
    device.get_recent_items = AsyncMock(
        return_value=[MusicCastListItem(4, "My Station")]
    )
    device.get_mc_playlist_names = AsyncMock(return_value=["Party", "Chill"])
    device.get_mc_playlist = AsyncMock(return_value=tracks)
    device.play_queue_item = AsyncMock()
    device.recall_recent_item = AsyncMock()
    device.play_mc_playlist = AsyncMock()
    device.recall_tuner_preset = AsyncMock()
    return device


async def _setup(hass: HomeAssistant, config_entry: MockConfigEntry) -> None:
    """Set up the media player platform."""
    config_entry.add_to_hass(hass)
    with patch(
        "homeassistant.components.yamaha_musiccast.PLATFORMS", [Platform.MEDIA_PLAYER]
    ):
        assert await hass.config_entries.async_setup(config_entry.entry_id)
        await hass.async_block_till_done()


async def _browse(
    hass_ws_client: WebSocketGenerator, content_id: str | None = None
) -> dict:
    """Browse media through the websocket API and return the response."""
    client = await hass_ws_client()
    message = {"type": "media_player/browse_media", "entity_id": ENTITY_ID}
    if content_id is not None:
        message["media_content_id"] = content_id
        message["media_content_type"] = MediaType.MUSIC
    await client.send_json_auto_id(message)
    return await client.receive_json()


async def _play(hass: HomeAssistant, content_id: str) -> None:
    """Play media through the media player service."""
    await hass.services.async_call(
        MEDIA_PLAYER_DOMAIN,
        MediaPlayerService.PLAY_MEDIA,
        {
            TargetKey.ENTITY_ID: ENTITY_ID,
            MediaPlayerServiceArgument.MEDIA_CONTENT_ID: content_id,
            MediaPlayerServiceArgument.MEDIA_CONTENT_TYPE: MediaType.MUSIC,
        },
        blocking=True,
    )


@pytest.mark.usefixtures("device")
async def test_browse_root(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    mock_config_entry: MockConfigEntry,
) -> None:
    """Test the root lists the lists of the device."""
    await _setup(hass, mock_config_entry)

    response = await _browse(hass_ws_client)

    assert response["success"]
    assert [
        (child["title"], child["media_content_id"], child["can_expand"])
        for child in response["result"]["children"]
    ] == [
        ("Presets", "presets", True),
        ("NET RADIO", "input:net_radio", True),
        ("Play queue", "play_queue", True),
        ("MusicCast playlists", "mc_playlists", True),
        ("Recently played", "recent", True),
        ("Tuner presets", "tuner_presets", True),
    ]


@pytest.mark.usefixtures("device")
@pytest.mark.parametrize(
    ("content_id", "title", "children"),
    [
        (
            "play_queue",
            "Play queue",
            [
                ("First", "play_queue:0", True, False),
                ("Second", "play_queue:1", True, False),
            ],
        ),
        (
            "recent",
            "Recently played",
            [("My Station", "recent:4", True, False)],
        ),
        (
            "mc_playlists",
            "MusicCast playlists",
            [
                ("Party", "mc_playlists:1", True, True),
                ("Chill", "mc_playlists:2", True, True),
            ],
        ),
        (
            "mc_playlists:2",
            "Chill",
            [
                ("First", "mc_playlists:2:0", True, False),
                ("Second", "mc_playlists:2:1", True, False),
            ],
        ),
        (
            "tuner_presets",
            "Tuner presets",
            [
                ("1 - FM One", "tuner_presets:fm:1", True, False),
                ("3 - FM 101.50 MHz", "tuner_presets:fm:3", True, False),
                ("2 - DAB 4711", "tuner_presets:dab:2", True, False),
            ],
        ),
    ],
)
async def test_browse_list(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    mock_config_entry: MockConfigEntry,
    content_id: str,
    title: str,
    children: list[tuple[str, str, bool, bool]],
) -> None:
    """Test browsing the lists of the device."""
    await _setup(hass, mock_config_entry)

    response = await _browse(hass_ws_client, content_id)

    assert response["success"]
    result = response["result"]
    assert result["title"] == title
    assert [
        (
            child["title"],
            child["media_content_id"],
            child["can_play"],
            child["can_expand"],
        )
        for child in result["children"]
    ] == children


async def test_browse_list_error(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    device: MagicMock,
    mock_config_entry: MockConfigEntry,
) -> None:
    """Test a list the device doesn't return."""
    device.get_recent_items.side_effect = MusicCastConnectionException
    await _setup(hass, mock_config_entry)

    response = await _browse(hass_ws_client, "recent")

    assert not response["success"]
    assert response["error"]["message"] == "Browsing recent failed"


@pytest.mark.parametrize(
    ("content_id", "method", "args"),
    [
        ("play_queue:1", "play_queue_item", (DEFAULT_ZONE, 1)),
        ("recent:4", "recall_recent_item", (DEFAULT_ZONE, 4)),
        ("mc_playlists:2", "play_mc_playlist", (DEFAULT_ZONE, 2, 0)),
        ("mc_playlists:2:1", "play_mc_playlist", (DEFAULT_ZONE, 2, 1)),
        ("tuner_presets:fm:3", "recall_tuner_preset", (DEFAULT_ZONE, "fm", 3)),
    ],
)
async def test_play_list_entry(
    hass: HomeAssistant,
    device: MagicMock,
    mock_config_entry: MockConfigEntry,
    content_id: str,
    method: str,
    args: tuple[str | int, ...],
) -> None:
    """Test playing the entries of the lists."""
    await _setup(hass, mock_config_entry)

    await _play(hass, content_id)

    getattr(device, method).assert_awaited_once_with(*args)


@pytest.mark.usefixtures("device")
async def test_play_whole_list(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry
) -> None:
    """Test a list that can't be played as a whole is refused."""
    await _setup(hass, mock_config_entry)

    with pytest.raises(HomeAssistantError) as exc_info:
        await _play(hass, "recent")

    assert exc_info.value.translation_key == "device_list_entry_not_playable"
