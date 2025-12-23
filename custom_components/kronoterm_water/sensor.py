import logging
import re
from typing import Any, Dict, List, Optional

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.entity import EntityCategory
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, CoordinatorEntity
from homeassistant.components.sensor import (
    SensorEntity,
    SensorDeviceClass,
    SensorStateClass,
)

from .const import (
    DOMAIN,
    SENSOR_DEFINITIONS,
    ENUM_SENSOR_DEFINITIONS,
    SensorDefinition,
    EnumSensorDefinition,
    diagnostic_sensor_keys,
    diagnostic_enum_keys,
)
from .entities import KronotermJsonBase

_LOGGER = logging.getLogger(__name__)


# -----------------------------------------------------------------------------
# SENSOR CLASSES
# -----------------------------------------------------------------------------

class KronotermNumericSensor(KronotermJsonBase, SensorEntity):
    """Numeric sensor reading from JSON."""

    def __init__(
        self,
        coordinator: DataUpdateCoordinator,
        json_path: List[str],
        name: str,
        unit: Optional[str],
        device_info: Dict[str, Any],
        scale: float = 1.0,
        icon: Optional[str] = None,
    ) -> None:
        super().__init__(coordinator, json_path, name, device_info)
        self._scale = scale
        self._unit = unit
        self._icon = icon
        # Use config entry ID for stable unique_id
        self._unique_id = f"{coordinator.config_entry.entry_id}_{name}"

    @property
    def unique_id(self) -> str:
        return self._unique_id

    @property
    def icon(self) -> Optional[str]:
        return self._icon

    @property
    def native_unit_of_measurement(self) -> Optional[str]:
        return self._unit

    def _process_value(self, raw_value: Any) -> Optional[float]:
        if isinstance(raw_value, str):
            raw_value = re.sub(r"[^\d\.\-]", "", raw_value)
        if raw_value == "":
            return None
        val = float(raw_value)
        if self._scale != 1:
            val *= self._scale
        return round(val, 2)

    @property
    def native_value(self) -> Optional[float]:
        return self._compute_value()


class KronotermEnumSensor(KronotermJsonBase, SensorEntity):
    """Enumerated sensor reading from JSON."""

    def __init__(
        self,
        coordinator: DataUpdateCoordinator,
        json_path: List[str],
        name: str,
        options: Dict[str, str],
        device_info: Dict[str, Any],
        icon: Optional[str] = None,
    ) -> None:
        super().__init__(coordinator, json_path, name, device_info)
        self._options = options
        self._icon = icon
        # Use config entry ID for stable unique_id
        self._unique_id = f"{coordinator.config_entry.entry_id}_{name}"
        self._attr_device_class = SensorDeviceClass.ENUM
        self._attr_options = list(self._options.values())

    @property
    def unique_id(self) -> str:
        return self._unique_id

    @property
    def icon(self) -> Optional[str]:
        return self._icon

    @property
    def native_value(self) -> Optional[str]:
        raw_value = self._get_json_value()
        if raw_value is None:
            return None
        try:
            # Convert to string for lookup
            str_val = str(raw_value)
            return self._options.get(str_val)
        except (ValueError, TypeError):
            _LOGGER.debug(
                "Could not map enum value '%s' for sensor %s (path %s)",
                raw_value,
                self._name_key,
                self._json_path,
            )
            return None


class KronotermJsonSensor(CoordinatorEntity, SensorEntity):
    """Sensor reading nested JSON fields."""

    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: DataUpdateCoordinator,
        device_info: Dict[str, Any],
        unique_id_suffix: str,
        translation_key: str,
        data_path: List[str],
        unit: Optional[str] = None,
        icon: Optional[str] = None,
        device_class: Optional[SensorDeviceClass] = None,
        state_class: Optional[SensorStateClass] = None,
    ) -> None:
        super().__init__(coordinator)
        self._device_info = device_info
        self._data_path = data_path
        self._attr_translation_key = translation_key
        self._attr_unique_id = f"{coordinator.config_entry.entry_id}_{DOMAIN}_{unique_id_suffix}"
        self._attr_native_unit_of_measurement = unit
        self._attr_icon = icon
        self._attr_device_class = device_class
        self._attr_state_class = state_class

    @property
    def device_info(self) -> Dict[str, Any]:
        return self._device_info

    @property
    def native_value(self) -> Optional[float]:
        value = self.coordinator.data
        if not value:
            return None
        try:
            for key in self._data_path:
                value = value[key]
            if value is None or value in ("-60.0", "unknown", "unavailable"):
                return None
            if isinstance(value, str):
                value = re.sub(r"[^\d\.\-]", "", value)
                if value == "":
                    return None
            return round(float(value), 2)
        except (KeyError, IndexError, TypeError, ValueError):
            return None


# -----------------------------------------------------------------------------
# SETUP ENTRY
# -----------------------------------------------------------------------------

async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> bool:
    coordinator = hass.data.get(DOMAIN, {}).get("coordinator")
    if not coordinator:
        _LOGGER.error("No Kronoterm coordinator found.")
        return False

    device_info = coordinator.shared_device_info
    if not coordinator.data:
        _LOGGER.warning("No data from Kronoterm. Skipping sensors.")
        return False

    all_entities = []

    # Standard numeric sensors
    for sensor_def in SENSOR_DEFINITIONS:
        ent = KronotermNumericSensor(
            coordinator=coordinator,
            json_path=sensor_def.json_path,
            name=sensor_def.key,
            unit=sensor_def.unit,
            device_info=device_info,
            scale=sensor_def.scaling,
            icon=sensor_def.icon,
        )

        if sensor_def.key in diagnostic_sensor_keys:
            ent._attr_entity_category = EntityCategory.DIAGNOSTIC

        # Apply device/state classes based on unit
        if sensor_def.unit == "°C":
            ent._attr_device_class = SensorDeviceClass.TEMPERATURE
            ent._attr_state_class = SensorStateClass.MEASUREMENT

        all_entities.append(ent)

    # Enum sensors
    for enum_def in ENUM_SENSOR_DEFINITIONS:
        ent = KronotermEnumSensor(
            coordinator,
            enum_def.json_path,
            enum_def.key,
            enum_def.options,
            device_info,
            enum_def.icon,
        )
        if enum_def.key in diagnostic_enum_keys:
            ent._attr_entity_category = EntityCategory.DIAGNOSTIC
        all_entities.append(ent)

    if all_entities:
        async_add_entities(all_entities)
        _LOGGER.info(
            "Added %d numeric sensors, %d enum sensors (total %d)",
            len([s for s in all_entities if isinstance(s, KronotermNumericSensor)]),
            len([s for s in all_entities if isinstance(s, KronotermEnumSensor)]),
            len(all_entities),
        )
    else:
        _LOGGER.info("No sensors added.")
    return True
