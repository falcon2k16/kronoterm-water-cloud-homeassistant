"""
entities.py
-----------
This file houses all Kronoterm base entity classes for improved maintainability.
"""

import logging
import re
from typing import Any, Dict, List, Optional, Union

from homeassistant.helpers.update_coordinator import (
    CoordinatorEntity,
    DataUpdateCoordinator,
)
from homeassistant.components.binary_sensor import BinarySensorEntity

from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)


class KronotermJsonBase(CoordinatorEntity):
    """
    Base class for Kronoterm JSON-based entities.
    It uses a DataUpdateCoordinator to fetch data from JSON API.
    """

    def __init__(
        self,
        coordinator: DataUpdateCoordinator,
        json_path: List[str],
        name: str,
        device_info: Dict[str, Any],
    ) -> None:
        super().__init__(coordinator)
        self._json_path: List[str] = json_path
        self._name_key: str = name  # Store as translation key
        self._device_info: Dict[str, Any] = device_info
        self._unique_id: Optional[str] = None
        self._attr_has_entity_name = True
        self._attr_translation_key = name  # Set translation key directly

    def _get_json_value(self) -> Optional[Any]:
        """
        Retrieve the value from the JSON response using the path.
        Returns None if not found.
        """
        if not self.coordinator.data:
            return None

        # Navigate through the JSON structure
        data = self.coordinator.data.get("main", {})
        for key in self._json_path:
            if isinstance(data, dict):
                data = data.get(key)
                if data is None:
                    return None
            else:
                return None
        return data

    def _compute_value(self) -> Optional[Union[float, int, str]]:
        """
        Common routine: retrieve and parse the raw value. Return None if missing/invalid.
        """
        raw_value = self._get_json_value()
        if raw_value is None:
            return None
        try:
            return self._process_value(raw_value)
        except (ValueError, TypeError, AttributeError) as ex:
            _LOGGER.debug(
                "Error processing value for path %s (%s): %s",
                self._json_path,
                self._name_key,
                ex,
            )
            return None

    def _process_value(self, raw_value: Any) -> Any:
        """Default pass-through. Subclasses may override for scaling, etc."""
        return raw_value

    @property
    def should_poll(self) -> bool:
        """Coordinator-based entities do not poll on their own."""
        return False

    @property
    def available(self) -> bool:
        """
        Available if the last update succeeded and coordinator data is present.
        Note: We don't check if _get_json_value() is None because some sensors
        may legitimately return None as a value (e.g., when a feature is not active).
        """
        return bool(
            self.coordinator.last_update_success
            and self.coordinator.data
        )

    @property
    def device_info(self) -> Dict[str, Any]:
        """Return the device info shared by Kronoterm entities."""
        return self._device_info


class KronotermBinarySensor(KronotermJsonBase, BinarySensorEntity):
    """
    A binary sensor reading from JSON API.
    """

    def __init__(
        self,
        coordinator: DataUpdateCoordinator,
        json_path: List[str],
        name: str,
        device_info: Dict[str, Any],
        icon: Optional[str] = None,
    ) -> None:
        super().__init__(coordinator, json_path, name, device_info)
        self._icon: Optional[str] = icon
        # Use config entry ID for stable unique_id
        self._unique_id = f"{coordinator.config_entry.entry_id}_{name}"

    @property
    def unique_id(self) -> str:
        return self._unique_id

    @property
    def icon(self) -> Optional[str]:
        return self._icon

    @property
    def is_on(self) -> bool:
        """Return True if the value indicates ON."""
        try:
            raw_value = self._get_json_value()
            if raw_value is not None:
                # Handle both string and int values
                if isinstance(raw_value, str):
                    return raw_value not in ("0", "", "false", "False")
                return bool(int(raw_value))
        except (ValueError, TypeError, AttributeError) as ex:
            _LOGGER.error(
                "Error processing binary sensor value for path %s (%s): %s",
                self._json_path,
                self._name_key,
                ex,
            )
        return False
