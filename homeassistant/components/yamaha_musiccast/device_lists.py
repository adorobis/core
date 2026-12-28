"""Browse and play the lists a MusicCast device keeps itself."""

from enum import StrEnum

from aiomusiccast.features import DeviceFeature
from aiomusiccast.musiccast_data import MusicCastListItem, MusicCastTunerPreset
from aiomusiccast.musiccast_device import MusicCastDevice

from homeassistant.components.media_player import BrowseMedia, MediaClass, MediaType


class DeviceList(StrEnum):
    """Lists of a device, used as the start of their media content IDs."""

    PLAY_QUEUE = "play_queue"
    PLAYLISTS = "mc_playlists"
    RECENT = "recent"
    TUNER_PRESETS = "tuner_presets"


LIST_TITLES = {
    DeviceList.PLAY_QUEUE: "Play queue",
    DeviceList.PLAYLISTS: "MusicCast playlists",
    DeviceList.RECENT: "Recently played",
    DeviceList.TUNER_PRESETS: "Tuner presets",
}

LIST_FEATURES = {
    DeviceList.PLAY_QUEUE: DeviceFeature.PLAY_QUEUE,
    DeviceList.PLAYLISTS: DeviceFeature.MC_PLAYLIST,
    DeviceList.RECENT: DeviceFeature.RECENT_INFO,
}


def _folder(
    content_id: str,
    title: str,
    children: list[BrowseMedia] | None = None,
    *,
    can_play: bool = False,
) -> BrowseMedia:
    """Return a browse item that can be opened."""
    return BrowseMedia(
        title=title,
        media_class=MediaClass.DIRECTORY,
        media_content_id=content_id,
        media_content_type=MediaType.MUSIC,
        can_play=can_play,
        can_expand=True,
        children=children,
    )


def _track(content_id: str, title: str, thumbnail: str | None = None) -> BrowseMedia:
    """Return a browse item that can be played."""
    return BrowseMedia(
        title=title,
        media_class=MediaClass.TRACK,
        media_content_id=content_id,
        media_content_type=MediaType.MUSIC,
        can_play=True,
        can_expand=False,
        thumbnail=thumbnail,
    )


def _tracks(content_id: str, items: list[MusicCastListItem]) -> list[BrowseMedia]:
    """Return the entries of a list as browse items."""
    return [
        _track(f"{content_id}:{item.index}", item.text, item.thumbnail)
        for item in items
    ]


def _tuner_preset_title(preset: MusicCastTunerPreset) -> str:
    """Return the station name of a tuner preset, or its frequency."""
    if preset.text:
        return preset.text
    if preset.band == "fm":
        return f"FM {preset.number / 1000:.2f} MHz"
    return f"{preset.band.upper()} {preset.number}"


def get_device_lists(musiccast: MusicCastDevice, zone_id: str) -> list[BrowseMedia]:
    """Return the lists a zone can play from."""
    lists = [
        device_list
        for device_list, feature in LIST_FEATURES.items()
        if feature in musiccast.features
    ]
    if (
        musiccast.data.tuner_preset_type is not None
        and "tuner" in musiccast.data.zones[zone_id].input_list
    ):
        lists.append(DeviceList.TUNER_PRESETS)
    return [_folder(device_list, LIST_TITLES[device_list]) for device_list in lists]


async def async_browse_device_list(
    musiccast: MusicCastDevice, content_id: str
) -> BrowseMedia:
    """Return a list of the device with its entries."""
    name, _, bank = content_id.partition(":")
    device_list = DeviceList(name)
    title = LIST_TITLES[device_list]

    if device_list is DeviceList.PLAY_QUEUE:
        queue = await musiccast.get_play_queue()
        children = _tracks(content_id, queue.items)
    elif device_list is DeviceList.RECENT:
        children = _tracks(content_id, await musiccast.get_recent_items())
    elif device_list is DeviceList.TUNER_PRESETS:
        children = [
            _track(
                f"{content_id}:{band}:{preset.num}",
                f"{preset.num} - {_tuner_preset_title(preset)}",
            )
            for band in musiccast.tuner_preset_bands
            for preset in await musiccast.get_tuner_presets(band)
        ]
    else:
        names = await musiccast.get_mc_playlist_names()
        if bank:
            title = names[int(bank) - 1]
            children = _tracks(content_id, await musiccast.get_mc_playlist(int(bank)))
        else:
            children = [
                _folder(f"{content_id}:{number}", playlist, can_play=True)
                for number, playlist in enumerate(names, 1)
            ]

    return _folder(content_id, title, children)


async def async_play_device_list(
    musiccast: MusicCastDevice, zone_id: str, content_id: str
) -> None:
    """Play an entry of a list of the device."""
    name, *path = content_id.split(":")
    device_list = DeviceList(name)

    if device_list is DeviceList.PLAY_QUEUE:
        (index,) = path
        await musiccast.play_queue_item(zone_id, int(index))
    elif device_list is DeviceList.RECENT:
        (index,) = path
        await musiccast.recall_recent_item(zone_id, int(index))
    elif device_list is DeviceList.TUNER_PRESETS:
        band, number = path
        await musiccast.recall_tuner_preset(zone_id, band, int(number))
    else:
        bank, *track = path
        await musiccast.play_mc_playlist(
            zone_id, int(bank), int(track[0]) if track else 0
        )
