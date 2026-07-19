# core/serial_manager.py
"""
Cross-platform Arduino serial communication manager.

Handles automatic port detection on Windows, macOS, and Linux,
plus thread-safe reading / writing and graceful reconnection.

Dependencies:
    pip install pyserial
"""

import platform
import threading
import time
from typing import Callable, List, Optional

try:
    import serial
    import serial.tools.list_ports
    SERIAL_AVAILABLE = True
except ImportError:
    SERIAL_AVAILABLE = False


# ── Platform-specific port prefix hints ──────────────────────────────────────
_PORT_HINTS = {
    "Windows": ["COM"],
    "Darwin":  ["/dev/tty.usbmodem", "/dev/tty.usbserial", "/dev/cu.usbmodem", "/dev/cu.usbserial"],
    "Linux":   ["/dev/ttyUSB", "/dev/ttyACM"],
}


def list_arduino_ports() -> List[str]:
    """
    Returns a list of serial port names that are likely Arduino devices,
    filtered by platform-specific prefixes.
    """
    if not SERIAL_AVAILABLE:
        return []

    system = platform.system()
    hints  = _PORT_HINTS.get(system, [])
    ports  = serial.tools.list_ports.comports()

    candidates = [
        p.device for p in ports
        if any(p.device.startswith(h) for h in hints)
    ]

    # Fallback: return all ports if nothing matched the hints
    return candidates if candidates else [p.device for p in ports]


class SerialManager:
    """
    Thread-safe wrapper around a pyserial connection.

    Usage
    -----
        mgr = SerialManager(baud_rate=9600)
        mgr.set_data_callback(lambda line: print("Received:", line))
        mgr.connect()          # auto-detects Arduino port
        mgr.send("HEAT_ON")
        mgr.disconnect()
    """

    def __init__(
        self,
        port: Optional[str] = None,
        baud_rate: int = 9600,
        timeout: float = 2.0,
        reconnect_delay: float = 5.0,
    ) -> None:
        self.port            = port            # None → auto-detect
        self.baud_rate       = baud_rate
        self.timeout         = timeout
        self.reconnect_delay = reconnect_delay

        self._serial:   Optional[serial.Serial] = None
        self._lock      = threading.Lock()
        self._read_thread: Optional[threading.Thread] = None
        self._stop_event  = threading.Event()

        self._data_callback:  Optional[Callable[[str], None]] = None
        self._error_callback: Optional[Callable[[str], None]] = None
        self._connect_callback: Optional[Callable[[str], None]] = None

        self.connected = False

    # ── Callbacks ─────────────────────────────────────────────────────────────

    def set_data_callback(self, cb: Callable[[str], None]) -> None:
        """Called with each decoded line received from Arduino."""
        self._data_callback = cb

    def set_error_callback(self, cb: Callable[[str], None]) -> None:
        """Called with a human-readable error string on failures."""
        self._error_callback = cb

    def set_connect_callback(self, cb: Callable[[str], None]) -> None:
        """Called with the port name when a connection is established."""
        self._connect_callback = cb

    # ── Connection ────────────────────────────────────────────────────────────

    def connect(self, port: Optional[str] = None) -> bool:
        """
        Open the serial connection.  If *port* is None the first detected
        Arduino port is used.  Returns True on success.
        """
        if not SERIAL_AVAILABLE:
            self._emit_error("pyserial is not installed. Run: pip install pyserial")
            return False

        target_port = port or self.port or self._auto_detect_port()
        if not target_port:
            self._emit_error("No Arduino port found. Check USB connection.")
            return False

        try:
            with self._lock:
                if self._serial and self._serial.is_open:
                    self._serial.close()

                self._serial = serial.Serial(
                    port=target_port,
                    baudrate=self.baud_rate,
                    timeout=self.timeout,
                )
                self.port      = target_port
                self.connected = True

            if self._connect_callback:
                self._connect_callback(target_port)

            # Start background reader
            self._stop_event.clear()
            self._read_thread = threading.Thread(
                target=self._read_loop, daemon=True, name="SerialReader"
            )
            self._read_thread.start()
            return True

        except serial.SerialException as exc:
            self._emit_error(f"Failed to open {target_port}: {exc}")
            self.connected = False
            return False

    def disconnect(self) -> None:
        """Cleanly close the serial port and stop the reader thread."""
        self._stop_event.set()
        with self._lock:
            if self._serial and self._serial.is_open:
                self._serial.close()
            self.connected = False

    def reconnect(self) -> bool:
        """Disconnect then reconnect on the same port."""
        self.disconnect()
        time.sleep(self.reconnect_delay)
        return self.connect(self.port)

    # ── Send ──────────────────────────────────────────────────────────────────

    def send(self, message: str) -> bool:
        """
        Send a UTF-8 string to the Arduino (newline appended automatically).
        Returns True on success.
        """
        if not self.connected:
            self._emit_error("Cannot send — not connected.")
            return False

        try:
            with self._lock:
                if self._serial and self._serial.is_open:
                    self._serial.write((message.strip() + "\n").encode("utf-8"))
                    return True
        except serial.SerialException as exc:
            self._emit_error(f"Send error: {exc}")
            self.connected = False
        return False

    # ── Internal ──────────────────────────────────────────────────────────────

    def _auto_detect_port(self) -> Optional[str]:
        ports = list_arduino_ports()
        return ports[0] if ports else None

    def _read_loop(self) -> None:
        """Background thread: continuously read lines from Arduino."""
        while not self._stop_event.is_set():
            try:
                with self._lock:
                    ser = self._serial
                if ser and ser.is_open:
                    raw = ser.readline()
                    if raw:
                        line = raw.decode("utf-8", errors="replace").strip()
                        if line and self._data_callback:
                            self._data_callback(line)
                else:
                    time.sleep(0.1)
            except serial.SerialException as exc:
                self._emit_error(f"Read error: {exc}")
                self.connected = False
                # Attempt reconnect after delay
                if not self._stop_event.is_set():
                    time.sleep(self.reconnect_delay)
                    self.reconnect()
                break
            except Exception:
                time.sleep(0.1)

    def _emit_error(self, msg: str) -> None:
        print(f"[SerialManager] ERROR: {msg}")
        if self._error_callback:
            self._error_callback(msg)