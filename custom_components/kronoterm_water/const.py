from typing import NamedTuple, Dict, List, Set, Optional

DOMAIN = "kronoterm_water"
BASE_URL = "https://cloud.kronoterm.com/dhws/jsoncgi.php"

# ----------------------------------------------------------------------------
# Default intervals/timeouts
# ----------------------------------------------------------------------------
DEFAULT_SCAN_INTERVAL = 1  # 5 minutes
REQUEST_TIMEOUT = 10       # 10 seconds
MAX_RETRY_ATTEMPTS = 3
RETRY_DELAY_BASE = 2       # seconds (will be raised to power of attempt number)

# ----------------------------------------------------------------------------
# API Query definitions
# ----------------------------------------------------------------------------
# Queries for GETting data (fetching state)
API_QUERIES_GET = {
    "menu": {"Menu": "1"},
    "main": {"TopPage": "1", "Subpage": "1"},
    "info": {"TopPage": "2", "Subpage": "7"},
}

# ----------------------------------------------------------------------------
# Sensor definitions (for generic sensor platform)
# ----------------------------------------------------------------------------

class SensorDefinition(NamedTuple):
    """A definition for a standard numeric sensor."""
    json_path: List[str]  # Path to JSON value, e.g., ["GlobalOverview", "boiler_temp"]
    key: str  # Translation key
    unit: Optional[str]
    icon: str
    scaling: float = 1.0
    diagnostic: bool = False

class EnumSensorDefinition(NamedTuple):
    """A definition for a sensor with enumerated string values."""
    json_path: List[str]  # Path to JSON value
    key: str  # Translation key
    options: Dict[str, str]  # Map string values to translation keys
    icon: str
    diagnostic: bool = False

class BinarySensorDefinition(NamedTuple):
    """A definition for a binary sensor."""
    json_path: List[str]  # Path to JSON value
    key: str  # Translation key
    icon: str
    diagnostic: bool = False

# List of all standard sensors to be created.
SENSOR_DEFINITIONS: List[SensorDefinition] = [
    # Primary Water Heater Sensors
    SensorDefinition(["GlobalOverview", "boiler_temp"], "boiler_temperature", "°C", "mdi:water-boiler", 1),
    SensorDefinition(["BasicData", "boiler_setpoint"], "boiler_setpoint", "°C", "mdi:water-boiler", 1),
    SensorDefinition(["BasicData", "boiler_calc_temp"], "boiler_target_temp", "°C", "mdi:water-boiler", 1),

    # System Temperatures
    SensorDefinition(["GlobalOverview", "ext_src_temp"], "external_source_temperature", "°C", "mdi:thermometer", 1),
    SensorDefinition(["GlobalOverview", "inlet_air_temp"], "inlet_air_temperature", "°C", "mdi:weather-sunny", 1),

    # Configuration Sensors
    SensorDefinition(["BasicData", "boiler_eco_offset"], "boiler_eco_mode_temperature_offset", "°C", "mdi:thermometer-minus", 1, True),
    SensorDefinition(["BasicData", "boiler_comf_offset"], "boiler_comfort_mode_temperature_offset", "°C", "mdi:thermometer-plus", 1, True),
    SensorDefinition(["BasicData", "boiler_temp_min"], "boiler_minimum_temperature", "°C", "mdi:thermometer-low", 1, True),
    SensorDefinition(["BasicData", "boiler_temp_max"], "boiler_maximum_temperature", "°C", "mdi:thermometer-high", 1, True),
]

# List of all enumeration sensors to be created.
ENUM_SENSOR_DEFINITIONS: List[EnumSensorDefinition] = [
    EnumSensorDefinition(
        ["StatusBar", "default_mode"],
        "operating_mode",
        {
            "0": "off",
            "1": "normal",
            "2": "eco",
            "3": "comfort",
            "4": "comfort_plus",
            "5": "ext_source",
        },
        "mdi:water-boiler",
    ),
    EnumSensorDefinition(
        ["StatusBar", "active_program"],
        "active_program",
        {
            "0": "off",
            "1": "normal",
            "2": "eco",
            "3": "comfort",
            "4": "comfort_plus",
            "5": "ext_source",
        },
        "mdi:water-boiler",
        diagnostic=True
    ),
    EnumSensorDefinition(
        ["GlobalOverview", "heat_source_priority"],
        "heat_source_priority",
        {
            "0": "heat_pump",
            "1": "external_source",
        },
        "mdi:priority-high",
        diagnostic=True
    ),
    EnumSensorDefinition(
        ["StatusBar", "compressor_status"],
        "compressor_status",
        {
            "0": "off",
            "1": "starting",
            "2": "protection",
            "3": "on",
        },
        "mdi:engine",
        diagnostic=True
    ),
    EnumSensorDefinition(
        ["StatusBar", "add_src_status"],
        "additional_source_active",
        {
            "0": "off",
            "1": "electric_heater",
            "2": "external_source",
        },
        "mdi:fire",
        diagnostic=True
    ),
    EnumSensorDefinition(
        ["GlobalOverview", "desired_add_src"],
        "desired_additional_source",
        {
            "0": "not_set",
            "1": "electric_heater",
            "2": "external_source",
        },
        "mdi:thermometer",
        diagnostic=True),

]

# Binary sensor definitions for water heater
BINARY_SENSOR_DEFINITIONS: List[BinarySensorDefinition] = [
    BinarySensorDefinition(["StatusBar", "reserve_source_status"], "reserve_source_active", "mdi:flash"),
    BinarySensorDefinition(["StatusBar", "error_status"], "error_status", "mdi:alert-circle", diagnostic=True),
    BinarySensorDefinition(["StatusBar", "warning_status"], "warning_status", "mdi:alert", diagnostic=True),
    BinarySensorDefinition(["StatusBar", "holiday_mode_status"], "holiday_mode", "mdi:beach"),
    BinarySensorDefinition(["StatusBar", "remote_activation"], "remote_activation_signal", "mdi:remote", diagnostic=True),
    BinarySensorDefinition(["ConnectionStatus", "module"], "module_connected", "mdi:connection", diagnostic=True),
    BinarySensorDefinition(["ConnectionStatus", "cloud"], "cloud_connected", "mdi:cloud-check", diagnostic=True),
]

# ----------------------------------------------------------------------------
# Auto-generated Diagnostic Sets
# ----------------------------------------------------------------------------
diagnostic_sensor_keys: Set[str] = {
    s.key for s in SENSOR_DEFINITIONS if s.diagnostic
}

diagnostic_enum_keys: Set[str] = {
    s.key for s in ENUM_SENSOR_DEFINITIONS if s.diagnostic
}

diagnostic_binary_keys: Set[str] = {
    s.key for s in BINARY_SENSOR_DEFINITIONS if s.diagnostic
}
