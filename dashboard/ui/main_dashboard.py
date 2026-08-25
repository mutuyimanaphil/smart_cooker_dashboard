"""
ui/main_dashboard.py
MainDashboard — the top-level window shell.

v2.3 changes:
  - WeightAdvisorPanel removed from the right column.

Panel layout:
  ┌─────────────────────────────────────────────┐
  │              TOP BAR                        │
  ├──────────────────────┬──────────────────────┤
  │  SensorGrid          │  RelayPanel          │
  │  DeviceStatus        │  CookingModePanel    │
  │  LogPanel            │                      │
  └──────────────────────┴──────────────────────┘
"""

import sys
from datetime import datetime

from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget,
    QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QScrollArea
)
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QColor, QPalette

from ui.theme import COLORS, STYLESHEET
from ui.sensor_window   import SensorGrid
from ui.device_window   import DeviceStatus
from ui.relay_window    import RelayPanel
from ui.log_window      import LogPanel
from ui.settings_window import SettingsDialog
from ui.widgets         import StatusBadge
from ui.cooking_mode    import CookingModePanel


class MainDashboard(QMainWindow):
    """
    Top-level window.  Instantiate with an optional controller reference:
        dashboard = MainDashboard(controller=my_controller)
    The controller should implement:
        on_connect(port, baud)
        on_relay_toggle(relay_id, active)
        on_power_change(value)
    """

    def __init__(self, controller=None):
        super().__init__()
        self.controller = controller
        self._serial_port = "/dev/ttyUSB0"
        self._baud_rate   = 9600

        self.setWindowTitle("Smart Cooker Dashboard")
        self.setMinimumSize(1100, 720)
        self.resize(1280, 800)
        self.setStyleSheet(STYLESHEET)

        self._build_ui()
        self._start_clock()

    # ══════════════════════════════════════════════════════════════════════
    #  UI CONSTRUCTION
    # ══════════════════════════════════════════════════════════════════════
    def _build_ui(self):
        root = QWidget()
        self.setCentralWidget(root)
        root_layout = QVBoxLayout(root)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        root_layout.addWidget(self._build_topbar())

        # ── Content area ──────────────────────────────────────────────────
        content = QWidget()
        content.setStyleSheet(f"background: {COLORS['bg_primary']};")
        content_layout = QHBoxLayout(content)
        content_layout.setContentsMargins(20, 20, 20, 20)
        content_layout.setSpacing(16)

        # ── Panels ────────────────────────────────────────────────────────
        self.sensor_grid   = SensorGrid()
        self.device_status = DeviceStatus()
        self.log_panel     = LogPanel()
        self.relay_panel   = RelayPanel()
        self.cooking_panel = CookingModePanel()

        # ── LEFT column ───────────────────────────────────────────────────
        left = QVBoxLayout()
        left.setSpacing(14)
        left.addWidget(self.sensor_grid,   0)
        left.addWidget(self.device_status, 0)
        left.addWidget(self.log_panel,     1)

        # ── RIGHT column ──────────────────────────────────────────────────
        right_container = QWidget()
        right_container.setStyleSheet("background: transparent;")
        right_inner = QVBoxLayout(right_container)
        right_inner.setContentsMargins(0, 0, 4, 0)
        right_inner.setSpacing(14)
        right_inner.addWidget(self.relay_panel)
        right_inner.addWidget(self.cooking_panel)
        right_inner.addStretch(0)

        right_scroll = QScrollArea()
        right_scroll.setWidgetResizable(True)
        right_scroll.setWidget(right_container)
        right_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        right_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        right_scroll.setStyleSheet(f"""
            QScrollArea {{
                background: transparent;
                border: none;
            }}
            QScrollBar:vertical {{
                background: {COLORS['bg_secondary']};
                width: 5px;
                border-radius: 2px;
            }}
            QScrollBar::handle:vertical {{
                background: {COLORS['border_accent']};
                border-radius: 2px;
                min-height: 20px;
            }}
            QScrollBar::add-line:vertical,
            QScrollBar::sub-line:vertical {{ height: 0px; }}
        """)

        content_layout.addLayout(left, 3)
        content_layout.addWidget(right_scroll, 2)
        root_layout.addWidget(content)

        # ── Wire signals ───────────────────────────────────────────────────
        self.relay_panel.relay_changed.connect(self._on_relay_changed)
        self.relay_panel.power_changed.connect(self._on_power_changed)
        self.cooking_panel.mode_started.connect(self._on_mode_started)
        self.cooking_panel.mode_finished.connect(self._on_mode_finished)
        self.cooking_panel.mode_cancelled.connect(self._on_mode_cancelled)

    def _build_topbar(self):
        bar = QWidget()
        bar.setFixedHeight(58)
        bar.setStyleSheet(f"""
            background: {COLORS['bg_secondary']};
            border-bottom: 1px solid {COLORS['border']};
        """)
        layout = QHBoxLayout(bar)
        layout.setContentsMargins(24, 0, 24, 0)

        logo = QLabel("⚙  SMART COOKER")
        logo.setStyleSheet(f"""
            font-size: 15px; font-weight: bold;
            color: {COLORS['accent_cyan']}; letter-spacing: 3px;
        """)
        layout.addWidget(logo)
        layout.addStretch()

        self.status_badge = StatusBadge()
        layout.addWidget(self.status_badge)
        layout.addSpacing(20)

        self._clock_lbl = QLabel()
        self._clock_lbl.setStyleSheet(
            f"font-size: 12px; color: {COLORS['text_muted']}; letter-spacing: 1px;"
        )
        layout.addWidget(self._clock_lbl)
        layout.addSpacing(20)

        settings_btn = QPushButton("⚙ SETTINGS")
        settings_btn.setFixedWidth(110)
        settings_btn.setStyleSheet(f"""
            QPushButton {{
                background: transparent;
                border: 1px solid {COLORS['border_accent']};
                color: {COLORS['text_muted']};
                border-radius: 5px;
                font-size: 11px; letter-spacing: 1px;
                padding: 6px 12px;
            }}
            QPushButton:hover {{
                border-color: {COLORS['accent_blue']};
                color: {COLORS['accent_blue']};
            }}
        """)
        settings_btn.clicked.connect(self._open_settings)
        layout.addWidget(settings_btn)
        layout.addSpacing(8)

        self.connect_btn = QPushButton("CONNECT")
        self.connect_btn.setFixedWidth(100)
        self.connect_btn.setStyleSheet(f"""
            QPushButton {{
                background: transparent;
                border: 1px solid {COLORS['accent_cyan']};
                color: {COLORS['accent_cyan']};
                border-radius: 5px;
                font-size: 11px; letter-spacing: 2px;
                padding: 6px 12px;
            }}
            QPushButton:hover {{
                background: {COLORS['accent_cyan']};
                color: {COLORS['bg_primary']};
            }}
        """)
        self.connect_btn.clicked.connect(self._on_connect_clicked)
        layout.addWidget(self.connect_btn)

        return bar

    # ══════════════════════════════════════════════════════════════════════
    #  CLOCK
    # ══════════════════════════════════════════════════════════════════════
    def _start_clock(self):
        self._tick_clock()
        t = QTimer(self)
        t.timeout.connect(self._tick_clock)
        t.start(1000)

    def _tick_clock(self):
        self._clock_lbl.setText(datetime.now().strftime("%H:%M:%S"))

    # ══════════════════════════════════════════════════════════════════════
    #  SLOTS — user actions
    # ══════════════════════════════════════════════════════════════════════
    def _open_settings(self):
        dlg = SettingsDialog(
            current_port=self._serial_port,
            current_baud=str(self._baud_rate),
            parent=self,
        )
        dlg.settings_saved.connect(self._on_settings_saved)
        dlg.exec()

    def _on_settings_saved(self, port: str, baud: int):
        self._serial_port = port
        self._baud_rate   = baud
        self.log_panel.add_log("INFO", f"Settings updated: {port} @ {baud}")

    def _on_connect_clicked(self):
        self.log_panel.add_log("INFO", f"Connecting to {self._serial_port} @ {self._baud_rate}…")
        self.status_badge.set_state("BOOTING")
        if self.controller:
            self.controller.on_connect(self._serial_port, self._baud_rate)

    def _on_relay_changed(self, relay_id: str, active: bool):
        state = "ON" if active else "OFF"
        self.log_panel.add_log("INFO", f"{relay_id.replace('_', ' ').title()} → {state}")
        if relay_id == "relay_heater" and not active:
            self.sensor_grid.update_sensors(power=0.0)
        if self.controller:
            self.controller.on_relay_toggle(relay_id, active)

    def _on_power_changed(self, value: int):
        self.log_panel.add_log("INFO", f"Power level → {value}%")
        # Estimate power from duty cycle: 240 V × 9 A × pct
        estimated_watts = float(240 * 9 * value / 100)
        self.sensor_grid.update_sensors(power=estimated_watts)
        if self.controller:
            self.controller.on_power_change(value)

    def _on_mode_started(self, mode: str, power: int, duration: int):
        # v2.6 firmware: the dashboard NO LONGER sets heater power. The SSR
        # duty cycle is modulated automatically by the firmware from the
        # selected mode's temperature band (LOW 20-30C, MEDIUM 40-60C,
        # HIGH 70-100C) with a 60 s soft start. We only arm the gates and
        # select the mode. SET_POWER is intentionally NOT sent: it is ignored
        # while a mode is active and previously cleared the firmware's
        # dutyCycleMode flag, which could leave the relay un-driven.
        mins = duration // 60
        self.log_panel.add_log("OK", f"Cooking mode: {mode} | auto power | {mins} min")
        self.relay_panel.set_relay_state("relay_main",   True)
        self.relay_panel.set_relay_state("relay_heater", True)
        self.set_system_state("RUNNING")
        if self.controller:
            # Map every panel key (including the legacy "HARD" label) to a
            # firmware mode token. Previously "HARD" mapped to nothing, so the
            # hottest mode never sent SET_MODE_HIGH and the firmware stayed OFF.
            _mode_cmd = {
                "HARD":   "SET_MODE_HIGH",
                "HIGH":   "SET_MODE_HIGH",
                "MEDIUM": "SET_MODE_MEDIUM",
                "LOW":    "SET_MODE_LOW",
            }
            cmd = _mode_cmd.get(mode)
            if not cmd:
                self.log_panel.add_log("WARNING", f"Unknown mode '{mode}' — not sent")
                return
            # Order matters: arm main gate, close heater gate (this starts the
            # firmware soft start), then select the mode (engages modulation).
            self.controller.on_relay_toggle("relay_main",   True)
            self.controller.on_relay_toggle("relay_heater", True)
            self.controller.send_command(cmd)
            self.log_panel.add_log("INFO", f"Firmware mode → {cmd}")

    def _on_mode_finished(self, mode: str):
        self.log_panel.add_log("OK", f"✓ {mode} cooking complete — heater OFF")
        self.relay_panel.set_relay_state("relay_heater", False)
        self.sensor_grid.update_sensors(power=0.0)
        self.set_system_state("IDLE")
        if self.controller:
            # RELAY_HEATER_OFF stops the SSR; SET_MODE_OFF returns to idle.
            # No SET_POWER_0 — that command is unnecessary now and previously
            # cleared dutyCycleMode in a way that fought the mode logic.
            self.controller.on_relay_toggle("relay_heater", False)
            self.controller.send_command("SET_MODE_OFF")

    def _on_mode_cancelled(self):
        self.log_panel.add_log("WARNING", "Cooking cancelled by user")
        self.relay_panel.set_relay_state("relay_heater", False)
        self.sensor_grid.update_sensors(power=0.0)
        self.set_system_state("IDLE")
        if self.controller:
            self.controller.on_relay_toggle("relay_heater", False)
            self.controller.send_command("SET_MODE_OFF")

    # ══════════════════════════════════════════════════════════════════════
    #  PUBLIC API  — called by the controller bridge (always on main thread)
    # ══════════════════════════════════════════════════════════════════════

    def update_sensors(self, temperature=None, voltage=None, current=None,
                       power=None):
        self.sensor_grid.update_sensors(
            temperature=temperature, voltage=voltage,
            current=current, power=power
        )

    def update_device_status(self, port=None, baud=None, uptime=None,
                              last_packet=None, errors=None):
        self.device_status.update_status(
            port=port, baud=baud, uptime=uptime,
            last_packet=last_packet, errors=errors
        )

    def set_system_state(self, state: str):
        self.status_badge.set_state(state)
        self.log_panel.add_log("INFO", f"System state → {state}")

    def set_relay_state(self, relay_id: str, active: bool):
        self.relay_panel.set_relay_state(relay_id, active)

    def set_power_level(self, value: int):
        self.relay_panel.set_power_level(value)
        estimated_watts = float(240 * 9 * value / 100)
        self.sensor_grid.update_sensors(power=estimated_watts)

    def trigger_fault(self, message: str):
        self.relay_panel.emergency_off()
        self.cooking_panel.force_stop()
        self.status_badge.set_state("FAULT")
        self.log_panel.log_fault(message)

    def add_log(self, level: str, message: str):
        level_map = {
            "INFO":    "INFO",
            "WARNING": "WARNING",
            "ERROR":   "ERROR",
            "OK":      "OK",
            "FAULT":   "FAULT",
        }
        self.log_panel.add_log(level_map.get(level, "INFO"), message)


# ══════════════════════════════════════════════════════════════════════════
#  ENTRY POINT (standalone run for UI testing — no controller)
# ══════════════════════════════════════════════════════════════════════════
if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setStyle("Fusion")

    palette = QPalette()
    palette.setColor(QPalette.Window,        QColor(COLORS["bg_primary"]))
    palette.setColor(QPalette.WindowText,    QColor(COLORS["text_primary"]))
    palette.setColor(QPalette.Base,          QColor(COLORS["bg_secondary"]))
    palette.setColor(QPalette.AlternateBase, QColor(COLORS["bg_card"]))
    palette.setColor(QPalette.Text,          QColor(COLORS["text_primary"]))
    palette.setColor(QPalette.Button,        QColor(COLORS["bg_card"]))
    palette.setColor(QPalette.ButtonText,    QColor(COLORS["text_primary"]))
    app.setPalette(palette)

    window = MainDashboard()
    window.show()
    sys.exit(app.exec())