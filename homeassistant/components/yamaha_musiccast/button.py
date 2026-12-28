"""Button entities for MusicCast."""

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import override

from aiomusiccast.features import DeviceFeature
from aiomusiccast.musiccast_device import MusicCastDevice

from homeassistant.components.button import (
    ButtonDeviceClass,
    ButtonEntity,
    ButtonEntityDescription,
)
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import MusicCastConfigEntry, MusicCastDataUpdateCoordinator
from .entity import MusicCastDeviceEntity

PARALLEL_UPDATES = 1


@dataclass(frozen=True, kw_only=True)
class MusicCastButtonEntityDescription(ButtonEntityDescription):
    """Describes a button of a MusicCast device."""

    feature: DeviceFeature
    press_fn: Callable[[MusicCastDevice], Awaitable[None]]


BUTTONS = (
    MusicCastButtonEntityDescription(
        key="restart",
        device_class=ButtonDeviceClass.RESTART,
        entity_category=EntityCategory.CONFIG,
        feature=DeviceFeature.SYSTEM_REBOOT,
        press_fn=lambda device: device.reboot(),
    ),
    MusicCastButtonEntityDescription(
        key="restart_network_module",
        translation_key="restart_network_module",
        device_class=ButtonDeviceClass.RESTART,
        entity_category=EntityCategory.CONFIG,
        feature=DeviceFeature.NETWORK_REBOOT,
        press_fn=lambda device: device.reboot_network_module(),
    ),
    MusicCastButtonEntityDescription(
        key="cd_tray",
        translation_key="cd_tray",
        feature=DeviceFeature.CD,
        press_fn=lambda device: device.cd_toggle_tray(),
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: MusicCastConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up MusicCast button entities based on a config entry."""
    coordinator = entry.runtime_data

    async_add_entities(
        MusicCastButton(coordinator, description)
        for description in BUTTONS
        if description.feature in coordinator.musiccast.features
    )


class MusicCastButton(MusicCastDeviceEntity, ButtonEntity):
    """Representation of a button of a MusicCast device."""

    _attr_has_entity_name = True
    entity_description: MusicCastButtonEntityDescription

    def __init__(
        self,
        coordinator: MusicCastDataUpdateCoordinator,
        description: MusicCastButtonEntityDescription,
    ) -> None:
        """Initialize the button."""
        super().__init__(coordinator=coordinator)
        self.entity_description = description
        self._attr_unique_id = f"{self.device_id}_{description.key}"

    @override
    async def async_press(self) -> None:
        """Press the button."""
        await self.entity_description.press_fn(self.coordinator.musiccast)
