"""
main.py
Smart Cooker Dashboard — cross-platform entry point.
Runs on Linux, Windows, and macOS without code changes.

FIX SUMMARY vs original:
  1. Added ControllerBridge (QObject with Qt Signals) so all controller
     callbacks are dispatched to the main/UI thread via Qt.QueuedConnection.
     Without this, background-thread callbacks crash or silently freeze Qt.
  2. Wired on_log   → log panel so DB log events appear in the UI.
  3. Wired on_device_update → device status panel (uptime, port, baud, errors).
  4. Wired on_sensor_update with current + power (previously missing).
"""

import sys
import os
import platform

# ── Cross-platform HiDPI / scaling fix (must be set BEFORE QApplication) ──
os.environ.setdefault("QT_AUTO_SCREEN_SCALE_FACTOR", "1")

if platform.system() == "Windows":
    try:
        from ctypes import windll
        windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass

from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QColor, QPalette
from PySide6.QtCore import QObject, Signal, Qt  

from ui.main_dashboard import MainDashboard
from ui.theme import COLORS
from core.controller import SmartCookerController


# ── Thread-safe bridge ────────────────────────────────────────────────────────
# FIX: The controller loop runs in a background thread.  Qt forbids touching
# widgets from any thread other than the main thread.  Signals emitted from
# any thread are automatically queued and delivered on the main thread when
# the Qt event loop picks them up — making this the correct, safe bridge.

class ControllerBridge(QObject):
    """Qt Signal bridge between the background controller thread and the UI."""

    # sensor data dict  → update_sensors()
    sensor_signal  = Signal(object, object, object, object)
     # temperature, voltage, current, power — None until data arrives

    # system state string → set_system_state()
    state_signal   = Signal(str)

    # fault / alert message → trigger_fault()
    alert_signal   = Signal(str)

    # log entry  (level, message) → log_panel.add_log()
    log_signal     = Signal(str, str)

    # device status dict → update_device_status()
    device_signal  = Signal(str, str, str, str, str)      # port, baud, uptime, last_pkt, errors


# ── Palette ───────────────────────────────────────────────────────────────────

def build_palette() -> QPalette:
    palette = QPalette()
    palette.setColor(QPalette.Window,          QColor(COLORS["bg_primary"]))
    palette.setColor(QPalette.WindowText,      QColor(COLORS["text_primary"]))
    palette.setColor(QPalette.Base,            QColor(COLORS["bg_secondary"]))
    palette.setColor(QPalette.AlternateBase,   QColor(COLORS["bg_card"]))
    palette.setColor(QPalette.Text,            QColor(COLORS["text_primary"]))
    palette.setColor(QPalette.Button,          QColor(COLORS["bg_card"]))
    palette.setColor(QPalette.ButtonText,      QColor(COLORS["text_primary"]))
    palette.setColor(QPalette.Highlight,       QColor(COLORS["accent_blue"]))
    palette.setColor(QPalette.HighlightedText, QColor(COLORS["bg_primary"]))
    palette.setColor(QPalette.ToolTipBase,     QColor(COLORS["bg_card"]))
    palette.setColor(QPalette.ToolTipText,     QColor(COLORS["text_primary"]))
    return palette


# ── Environment check ─────────────────────────────────────────────────────────

def check_environment():
    os_name = platform.system()
    print(f"[INFO] OS        : {os_name} {platform.release()}")
    print(f"[INFO] Python    : {sys.version.split()[0]}")
    print(f"[INFO] Platform  : {platform.machine()}")

    if os_name == "Linux":
        import grp, pwd
        try:
            username = pwd.getpwuid(os.getuid()).pw_name
            groups   = [g.gr_name for g in grp.getgrall() if username in g.gr_mem]
            if "dialout" not in groups:
                print(
                    "\n[WARNING] You are not in the 'dialout' group.\n"
                    "          Serial port access may be denied.\n"
                    "          Fix: sudo usermod -aG dialout $USER\n"
                    "          Then log out and back in.\n"
                )
            else:
                print("[INFO] Serial group : dialout ✓")
        except Exception:
            pass

    if os_name == "Windows":
        print("[INFO] Serial ports will appear as COM3, COM4, etc.")
    if os_name == "Darwin":
        print("[INFO] Serial ports will appear as /dev/cu.usbserial-XXXX")

    try:
        import serial
        print(f"[INFO] pyserial   : {serial.VERSION} ✓")
    except ImportError:
        print("[WARNING] pyserial not installed. Run: pip install pyserial")

    print()


# ── Main ──────────────────────────────────────────────────────────────────────

def main():
    check_environment()

    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    app.setPalette(build_palette())
    app.setApplicationName("Smart Cooker Dashboard")
    app.setApplicationVersion("1.0.0")
    app.setOrganizationName("SmartCooker")

    # 1. Build the controller
    controller = SmartCookerController()

    # 2. Build the UI
    window = MainDashboard(controller=controller)

    """3
    . Create the thread-safe signal bridge
    .  All signals use Qt.QueuedConnection (default for cross-thread signals),
    .  so Qt safely delivers them on the main thread."""

    bridge = ControllerBridge()

    # ── Wire bridge signals → UI slots ────────────────────────────────────────

    # Sensor readings (temperature, voltage, current, power)
    bridge.sensor_signal.connect(
        lambda t, v, c, p: window.update_sensors(
            temperature=t, voltage=v, current=c, power=p
        )
    )

    # System state badge
    bridge.state_signal.connect(window.set_system_state)

    # Fault / alert
    bridge.alert_signal.connect(window.trigger_fault)

    # FIX: Log entries from controller now appear in the log panel
    bridge.log_signal.connect(
        lambda level, msg: window.add_log(level, msg)
    )

    # Device status panel now receives port / uptime / errors
    bridge.device_signal.connect(
        lambda port, baud, uptime, last_pkt, errors:
            window.update_device_status(
                port=port, baud=baud,
                uptime=uptime, last_packet=last_pkt, errors=errors
            )
    )

    # ── Wire controller callbacks → bridge emits ──────────────────────────────
    # These lambdas run on the background thread but only call Signal.emit(),
    # which is thread-safe in Qt.

    def _on_sensor(data: dict):
        # FIX: pass None through instead of or 0.0
        # "or 0.0" was converting None → 0.0, so sensor cards never showed "--"
        # for missing sensors — they all showed 0 immediately on connect.
        # Now None passes through and sensor_window keeps the card at "--"
        # until a real value arrives from Arduino.
        t = data.get("temperature")
        v = data.get("voltage")
        c = data.get("current")
        p = data.get("power")
        bridge.sensor_signal.emit(t, v, c, p)

    def _on_device(data: dict):
        bridge.device_signal.emit(
            data.get("port",        "--"),
            data.get("baud",        "--"),
            data.get("uptime",      "00:00:00"),
            data.get("last_packet", "--"),
            data.get("errors",      "0"),
        )

    controller.on_sensor_update = _on_sensor
    controller.on_state_change  = bridge.state_signal.emit
    controller.on_alert         = bridge.alert_signal.emit
    controller.on_log           = bridge.log_signal.emit   
    controller.on_device_update = _on_device

    # 4. Start the backend
    controller.initialize_system()
    controller.start_loop_async()

    window.show()

    exit_code = app.exec()
    controller.shutdown()
    sys.exit(exit_code)


if __name__ == "__main__":
    main()