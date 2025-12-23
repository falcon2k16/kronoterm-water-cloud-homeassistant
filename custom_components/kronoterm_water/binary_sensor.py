import logging
from typing import List

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.entity import EntityCategory

from .entities import KronotermBinarySensor
from .const import DOMAIN, BINARY_SENSOR_DEFINITIONS, diagnostic_binary_keys

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback
) -> bool:
    """Set up Kronoterm binary sensors from config entry."""
    data = hass.data.get(DOMAIN)
    if not data:
        _LOGGER.error("No data found in hass.data for domain %s", DOMAIN)
        return False

    coordinator = data.get("coordinator")
    if not coordinator:
        _LOGGER.error("Coordinator not found in hass.data[%s]", DOMAIN)
        return False

    shared_device_info = coordinator.shared_device_info

    binary_sensors = []
    for config in BINARY_SENSOR_DEFINITIONS:
        sensor = KronotermBinarySensor(
            coordinator=coordinator,
            json_path=config.json_path,
            name=config.key,  # Pass the translation key
            device_info=shared_device_info,
            icon=config.icon
        )

        # Set entity category for diagnostic sensors
        if config.key in diagnostic_binary_keys:
            sensor._attr_entity_category = EntityCategory.DIAGNOSTIC

        binary_sensors.append(sensor)

    async_add_entities(binary_sensors, update_before_add=True)
    return True
