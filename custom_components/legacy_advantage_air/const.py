"""Constants for Legacy Advantage Air."""
DOMAIN = "legacy_advantage_air"

# Configuration keys
CONF_HOST = "host"
CONF_PORT = "port"
CONF_PASSWORD = "password"

# Fan speeds (aligned with Home Assistant's const.py)
FAN_SPEEDS = ["low", "medium", "high"]
FAN_MAP = {"low": 1, "medium": 2, "high": 3}
FAN_REVERSE_MAP = {1: "low", 2: "medium", 3: "high"}

# Modes (using string literals to avoid import issues)
HVAC_MODES = ["cool", "heat", "fan_only", "off"]
MODE_MAP = {"cool": 1, "heat": 2, "fan_only": 3}
MODE_REVERSE_MAP = {1: "cool", 2: "heat", 3: "fan_only"}

# Default values
DEFAULT_PORT = 80