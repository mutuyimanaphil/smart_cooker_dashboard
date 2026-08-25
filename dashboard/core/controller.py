# core/controller.py
"""
SmartCookerController — central coordinator.

Thread safety:
  All on_* callbacks are called from the background ControllerLoop thread.
  In main.py they are wrapped in a Qt Signal bridge so Qt widget updates
  are always dispatched to the main thread via QueuedConnection.


  - Voltage: always static 240 V (never zeroed — no V sensor).
  - Current: always static 9 A  (never zeroed — no I sensor).
  - Power: mode-aware estimation = 240 × 9 × mode_power_pct/100
           → 0 W when heater gate is closed or thermostat is in cutoff hold.
  - datetime import moved to module level.
  - Serial value parsing hardened with strip() against CR/LF residuals.
"""

import datetime
import time
import threading
from typing import Optional, Callable

from core.db import get_connection
from core.serial_manager import SerialManager, list_arduino_ports

# ── Electrical nameplate constants (no physical sensors fitted) ───────────────
# Voltage and current are always shown at rated values on the dashboard.
# Power is calculated from the firmware duty-cycle and mode power-percentage.
_RATED_VOLTAGE_V = 240
_RATED_CURRENT_A =   9.0
_RATED_POWER_W   = _RATED_VOLTAGE_V * _RATED_CURRENT_A   # 2160 W at 100%

# Mode-specific average power estimates (W) when that mode is active and SSR
# is in its ON phase.  Matches the firmware duty cycles (30 / 65 / 100 %).
_MODE_POWER = {
    "LOW":    _RATED_POWER_W * 0.30,   # 648 W
    "MEDIUM": _RATED_POWER_W * 0.65,   # 1404 W
    "HIGH":   _RATED_POWER_W * 1.00,   # 2160 W
    "OFF":    0.0,
}

class State:
    BOOTING  = "BOOTING"
    IDLE     = "IDLE"
    RUNNING  = "RUNNING"
    FAULT    = "FAULT"
    SHUTDOWN = "SHUTDOWN"


class SmartCookerController:

    def __init__(self, baud_rate: int = 9600, loop_interval: float = 2.0) -> None:
        self.system_state  = State.BOOTING
        self.running       = False
        self.loop_interval = loop_interval

        # Model data
        self.temperature: Optional[float] = None
        self.power:       Optional[float] = None   
        self.relay_states: dict = {}
        self.mode:        str   = "OFF"           

        # Serial
        self._serial = SerialManager(baud_rate=baud_rate)
        self._serial.set_data_callback(self._on_serial_data)
        self._serial.set_error_callback(self._on_serial_error)
        self._serial.set_connect_callback(self._on_serial_connect)

        # UI callbacks — always invoked through the bridge in main.py
        self.on_state_change:  Optional[Callable[[str], None]]      = None
        self.on_sensor_update: Optional[Callable[[dict], None]]     = None
        self.on_alert:         Optional[Callable[[str], None]]      = None
        self.on_log:           Optional[Callable[[str, str], None]] = None
        self.on_device_update: Optional[Callable[[dict], None]]     = None

        self._loop_thread: Optional[threading.Thread] = None
        self._uptime_start = time.time()
        self._error_count  = 0

    # ── Public API ────────────────────────────────────────────────────────

    def initialize_system(self) -> None:
        print("[INIT] Loading configuration...")
        self._db_log("System boot started", "INFO")

        print("[INIT] Connecting to Arduino...")
        ports = list_arduino_ports()
        if ports:
            print(f"[INIT] Detected ports: {ports}")
            connected = self._serial.connect()
            if not connected:
                print("[INIT] Failed to connect to Arduino.")
                self._db_log("Arduino connection failed", "ERROR")
                self._set_state(State.FAULT)
                return
            self._set_state(State.IDLE)
            print("[READY] System initialized successfully.")
            return

        print("[INIT] No Arduino detected — hardware connection required.")
        self._db_log("No Arduino port found — hardware required", "ERROR")
        if self.on_alert:
            self.on_alert("No Arduino detected. Connect the device and restart.")
        self._set_state(State.FAULT)

    def start_loop(self) -> None:
        if self.system_state == State.FAULT:
            print("[LOOP] Main loop not started due to controller fault state.")
            return
        self._run_loop()

    def start_loop_async(self) -> None:
        if self.system_state == State.FAULT:
            print("[LOOP] Main loop not started due to controller fault state.")
            return
        self._loop_thread = threading.Thread(
            target=self._run_loop, daemon=True, name="ControllerLoop"
        )
        self._loop_thread.start()

    def shutdown(self) -> None:
        self.running = False
        self._serial.disconnect()
        self._set_state(State.SHUTDOWN)
        self._db_log("System shutdown", "INFO")
        print("[SHUTDOWN] System stopped safely.")

    def send_command(self, command: str) -> bool:
        self._db_log(f"Command requested: {command}", "INFO")
        self._db_save_command(command)

        if not self._serial.connected:
            print(f"[CMD FAIL] Not connected: {command}")
            self._db_log(f"Command failed (not connected): {command}", "ERROR")
            if self.on_alert:
                self.on_alert("Cannot send command — Arduino is not connected.")
            return False

        return self._serial.send(command)

    def get_available_ports(self):
        return list_arduino_ports()

    def on_connect(self, port: str, baud_rate: int):
        self._serial.disconnect()
        self._serial.baud_rate = baud_rate
        self.connect_port(port)

    def on_relay_toggle(self, relay_id: str, active: bool):
        device  = relay_id.replace('relay_', '').upper()
        state   = "ON" if active else "OFF"
        command = f"RELAY_{device}_{state}"
        self.send_command(command)

    def on_power_change(self, value: int):
        command = f"SET_POWER_{value}"
        self.send_command(command)

    def connect_port(self, port: str) -> bool:
        return self._serial.connect(port)

    # ── Core loop ─────────────────────────────────────────────────────────

    def _run_loop(self) -> None:
        self.running       = True
        self._uptime_start = time.time()
        self._set_state(State.RUNNING)
        print(f"[LOOP] System running... (Interval: {self.loop_interval}s)")

        while self.running:
            try:
                self._tick()
            except Exception as exc:
                print(f"[LOOP] Unexpected error: {exc}")
                self._db_log(f"Loop error: {exc}", "ERROR")
            time.sleep(self.loop_interval)

    def _tick(self) -> None:
        elapsed = int(time.time() - self._uptime_start)
        h, rem  = divmod(elapsed, 3600)
        m, s    = divmod(rem, 60)

        if self.on_device_update:
            self.on_device_update({
                "port":        self._serial.port or "--",
                "baud":        str(self._serial.baud_rate),
                "uptime":      f"{h:02d}:{m:02d}:{s:02d}",
                "last_packet": datetime.datetime.now().strftime("%H:%M:%S"),
                "errors":      str(self._error_count),
            })

        print(f"[TICK] state={self.system_state} | temp={self.temperature}°C | mode={self.mode}")

    # ── Serial callbacks ──────────────────────────────────────────────────

    def _on_serial_data(self, line: str) -> None:
        print(f"[SERIAL ←] {line}")

        
        parts = line.split(":", 1)
        if len(parts) < 2:
            return  

        tag   = parts[0].strip()
        value = parts[1].strip()   # strip() removes CR/LF and spaces

        if tag == "TEMP":
            try:
                self.temperature = float(value)
                self._db_save_sensor("temperature", self.temperature, "°C")
                self._notify_sensor_update()
            except ValueError:
                self._db_log(f"Bad TEMP value: {value!r}", "WARNING")

        elif tag == "POW":
            # Store firmware-reported power (reflects duty cycle + cutoff state)
            try:
                self.power = float(value)
                self._db_save_sensor("power", self.power, "W")
                self._notify_sensor_update()
            except ValueError:
                self._db_log(f"Bad POW value: {value!r}", "WARNING")

        # VOLT and CURR are static — firmware always sends 240.0 / 9.0
        # which matches our constants. Ignore and use constants for display.
        elif tag in ("VOLT", "CURR"):
            pass

        elif tag == "MODE":
            self.mode = value
            self._notify_sensor_update()

        elif tag == "FAULT":
            self._handle_fault(value)

        elif tag == "ACK":
            self._db_log(f"Arduino ACK: {value}", "INFO")
            if value.startswith("RELAY_"):
                sub = value.split("_")
                if len(sub) >= 3:
                    relay  = sub[1]
                    action = sub[-1]
                    self.relay_states[relay] = action
                    self._db_save_relay(relay, action)
                    self._db_save_device_status(relay, action)

        elif tag == "INFO":
            # Firmware info lines — log them but don't alter state.
            self._db_log(f"Arduino INFO: {value}", "INFO")

    def _on_serial_error(self, msg: str) -> None:
        print(f"[SERIAL ERROR] {msg}")
        self._error_count += 1
        self._db_log(f"Serial error: {msg}", "ERROR")
        if self.on_alert:
            self.on_alert(f"Serial error: {msg}")

    def _on_serial_connect(self, port: str) -> None:
        print(f"[SERIAL] Connected on {port}")
        self._db_log(f"Serial connected: {port}", "INFO")
        if self.on_device_update:
            self.on_device_update({
                "port": port,
                "baud": str(self._serial.baud_rate),
            })

    # ── Fault handling ────────────────────────────────────────────────────

    def _handle_fault(self, fault: str) -> None:
        print(f"[FAULT] {fault}")
        self._set_state(State.FAULT)
        self._db_log(f"FAULT: {fault}", "ERROR")
        self._serial.send("EMERGENCY_STOP")
        if self.on_alert:
            self.on_alert(f"⚠ FAULT: {fault}")

    # ── State management ──────────────────────────────────────────────────

    def _set_state(self, new_state: str) -> None:
        self.system_state = new_state
        self._db_save_device_status("system", new_state)
        if self.on_state_change:
            self.on_state_change(new_state)

    # ── Notification helpers ──────────────────────────────────────────────

    def _notify_sensor_update(self) -> None:
        if self.on_sensor_update:
            heater_on = self.relay_states.get("HEATER") == "ON"

            # Voltage / current: always static rated values (no sensors)
            display_voltage = _RATED_VOLTAGE_V
            display_current = _RATED_CURRENT_A

            # Power: use firmware-reported value if available;
            # it already accounts for duty cycle and modeCutoff hold.
            # Fall back to mode-table estimate if not yet received.
            if self.power is not None:
                display_power = self.power
            elif heater_on:
                display_power = _MODE_POWER.get(self.mode, 0.0)
            else:
                display_power = 0.0

            self.on_sensor_update({
                "temperature":  self.temperature,
                "voltage":      display_voltage,
                "current":      display_current,
                "power":        display_power,
                "relay_states": self.relay_states,
                "mode":         self.mode,
            })

    # ── DB helpers ────────────────────────────────────────────────────────

    def _db_log(self, event: str, severity: str = "INFO") -> None:
        conn = None
        try:
            conn = get_connection()
            conn.execute(
                "INSERT INTO system_log (event, severity) VALUES (?, ?)",
                (event, severity),
            )
            conn.commit()
        except Exception as exc:
            print(f"[DB] Log write failed: {exc}")
        finally:
            if conn:
                conn.close()
        if self.on_log:
            self.on_log(severity, event)

    def _db_save_sensor(self, name: str, value: float, unit: str) -> None:
        conn = None
        try:
            conn = get_connection()
            conn.execute(
                "INSERT INTO sensor_data (sensor_name, value, unit) VALUES (?, ?, ?)",
                (name, value, unit),
            )
            conn.commit()
        except Exception as exc:
            print(f"[DB] Sensor write failed: {exc}")
        finally:
            if conn:
                conn.close()

    def _db_save_relay(self, relay_name: str, action: str) -> None:
        conn = None
        try:
            conn = get_connection()
            conn.execute(
                "INSERT INTO relay_control (relay_name, action) VALUES (?, ?)",
                (relay_name, action),
            )
            conn.commit()
        except Exception as exc:
            print(f"[DB] Relay write failed: {exc}")
        finally:
            if conn:
                conn.close()

    def _db_save_device_status(self, device: str, status: str) -> None:
        conn = None
        try:
            conn = get_connection()
            conn.execute(
                "INSERT INTO device_status (device_name, status) VALUES (?, ?)",
                (device, status),
            )
            conn.commit()
        except Exception as exc:
            print(f"[DB] Device status write failed: {exc}")
        finally:
            if conn:
                conn.close()

    def _db_save_command(self, command: str) -> None:
        conn = None
        try:
            conn = get_connection()
            conn.execute(
                "INSERT INTO user_commands (command) VALUES (?)",
                (command,),
            )
            conn.commit()
        except Exception as exc:
            print(f"[DB] Command write failed: {exc}")
        finally:
            if conn:
                conn.close()