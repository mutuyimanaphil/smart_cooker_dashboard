# core/models.py
"""
Data models for the Smart Cooker Dashboard.
These are plain Python dataclasses 
Each model maps directly to a database table in db.py.
"""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional


# ── Sensor Reading ────────────────────────────────────────────────────────────
@dataclass
class SensorReading:
    """
    Maps to: sensor_data table
    Stores temperature, voltage, or any sensor value from Arduino.
    """
    sensor_name: str
    value:       float
    unit:        str                   = ""
    timestamp:   datetime              = field(default_factory=datetime.now)
    id:          Optional[int]         = None

    def __str__(self) -> str:
        return f"[{self.sensor_name}] {self.value}{self.unit} at {self.timestamp:%H:%M:%S}"


# ── Heater Sensor ─────────────────────────────────────────────────────────────
@dataclass
class HeaterSensor:
    """
    Maps to: heater_sensor table
    Dedicated model for heater temperature and voltage readings.
    """
    temperature: float
    voltage:     Optional[float]       = None
    timestamp:   datetime              = field(default_factory=datetime.now)
    id:          Optional[int]         = None

    @property
    def is_overheating(self) -> bool:
        """Returns True if temperature exceeds safe threshold."""
        return self.temperature > 100.0

    def __str__(self) -> str:
        v = f" | {self.voltage}V" if self.voltage is not None else ""
        return f"Heater: {self.temperature}°C{v} @ {self.timestamp:%H:%M:%S}"


# ── Relay State ───────────────────────────────────────────────────────────────
@dataclass
class RelayState:
    """
    Maps to: relay_control table
    Tracks the ON/OFF state of each relay (heater, fan, pump, etc.)
    """
    relay_name: str
    action:     str                    # "ON" or "OFF"
    timestamp:  datetime               = field(default_factory=datetime.now)
    id:         Optional[int]          = None

    @property
    def is_on(self) -> bool:
        return self.action.upper() == "ON"

    def __str__(self) -> str:
        return f"Relay [{self.relay_name}] → {self.action} @ {self.timestamp:%H:%M:%S}"


# ── Device Status ─────────────────────────────────────────────────────────────
@dataclass
class DeviceStatus:
    """
    Maps to: device_status table
    Tracks the current status of any device or the system itself.
    """
    device_name: str
    status:      str                   # e.g. "IDLE", "RUNNING", "FAULT"
    timestamp:   datetime              = field(default_factory=datetime.now)
    id:          Optional[int]         = None

    def __str__(self) -> str:
        return f"Device [{self.device_name}] → {self.status} @ {self.timestamp:%H:%M:%S}"


# ── System Log ────────────────────────────────────────────────────────────────
@dataclass
class SystemLog:
    """
    Maps to: system_log table
    Records system events with severity levels.
    """
    event:     str
    severity:  str                     = "INFO"   # INFO | WARNING | ERROR
    timestamp: datetime                = field(default_factory=datetime.now)
    id:        Optional[int]           = None

    # Severity levels for easy comparison
    SEVERITY_INFO    = "INFO"
    SEVERITY_WARNING = "WARNING"
    SEVERITY_ERROR   = "ERROR"

    @property
    def is_error(self) -> bool:
        return self.severity == "ERROR"

    @property
    def is_warning(self) -> bool:
        return self.severity == "WARNING"

    def __str__(self) -> str:
        return f"[{self.severity}] {self.event} @ {self.timestamp:%H:%M:%S}"


# ── User Command ──────────────────────────────────────────────────────────────
@dataclass
class UserCommand:
    """
    Maps to: user_commands table
    Records every command sent by the user and Arduino's response.
    """
    command:   str
    response:  Optional[str]           = None
    timestamp: datetime                = field(default_factory=datetime.now)
    id:        Optional[int]           = None

    # Known commands — use these constants in your UI buttons
    CMD_HEAT_ON       = "HEAT_ON"
    CMD_HEAT_OFF      = "HEAT_OFF"
    CMD_READ_SENSORS  = "READ_SENSORS"
    CMD_EMERGENCY_STOP = "EMERGENCY_STOP"
    CMD_RELAY_ON      = "RELAY_ON"
    CMD_RELAY_OFF     = "RELAY_OFF"

    @property
    def has_response(self) -> bool:
        return self.response is not None

    def __str__(self) -> str:
        r = f" → {self.response}" if self.response else ""
        return f"CMD: {self.command}{r} @ {self.timestamp:%H:%M:%S}"


# ── System State Snapshot ─────────────────────────────────────────────────────
@dataclass
class SystemSnapshot:
    """
    A live snapshot of the full system state.
    Used to pass data between controller and UI windows.
    Not stored in DB — lives only in memory.
    """
    state:        str                  = "IDLE"
    temperature:  Optional[float]      = None
    voltage:      Optional[float]      = None
    relay_states: dict                 = field(default_factory=dict)
    last_updated: datetime             = field(default_factory=datetime.now)
    serial_connected: bool             = False

    def update(self, **kwargs) -> None:
        """Update fields and refresh timestamp."""
        for key, value in kwargs.items():
            if hasattr(self, key):
                setattr(self, key, value)
        self.last_updated = datetime.now()

    def __str__(self) -> str:
        return (
            f"System: {self.state} | "
            f"Temp: {self.temperature}°C | "
            f"Volt: {self.voltage}V | "
            f"Serial: {'✓' if self.serial_connected else '✗'}"
        )