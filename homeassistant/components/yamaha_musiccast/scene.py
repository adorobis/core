"""Scene entities for MusicCast."""

from typing import Any, override

from aiomusiccast.features import ZoneFeature

from homeassistant.components.scene import Scene
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import MusicCastConfigEntry, MusicCastDataUpdateCoordinator
from .entity import MusicCastDeviceEntity

PARALLEL_UPDATES = 1


async def async_setup_entry(
    hass: HomeAssistant,
    entry: MusicCastConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up MusicCast scenes based on a config entry."""
    coordinator = entry.runtime_data

    async_add_entities(
        MusicCastScene(coordinator, zone_id, number)
        for zone_id, zone in coordinator.data.zones.items()
        if ZoneFeature.SCENE in zone.features
        for number in range(1, zone.scene_num + 1)
    )


class MusicCastScene(MusicCastDeviceEntity, Scene):
    """Representation of a scene stored on a MusicCast device."""

    _attr_has_entity_name = True
    _attr_translation_key = "scene"

    def __init__(
        self,
        coordinator: MusicCastDataUpdateCoordinator,
        zone_id: str,
        number: int,
    ) -> None:
        """Initialize the scene."""
        super().__init__(coordinator=coordinator)
        self._zone_id = zone_id
        self._number = number
        self._attr_translation_placeholders = {"number": str(number)}
        self._attr_unique_id = f"{self.device_id}_{number}"

    @override
    async def async_activate(self, **kwargs: Any) -> None:
        """Recall the scene."""
        await self.coordinator.musiccast.recall_scene(self._zone_id, self._number)
