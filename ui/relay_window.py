"""
ui/relay_window.py
RelayPanel — heater relay toggle + PWM power control knob.

Signals:
  relay_changed(relay_id, active)  → controller sends ON/OFF to Arduino
  power_changed(value)             → controller sends PWM 0–100 to Arduino

Flowchart mapping:
  Command Accepted → Activate Heater       (relay ON)
  Adjust Heating (PWM/Toggle)              (knob value)
  Maintain Temp (Cycle Relay)              (knob at set level)
  Fault Detected → Turn OFF all relays     (emergency_off)
"""

from PySide6.QtWidgets import (
    QVBoxLayout, QHBoxLayout, QPushButton, QLabel, QFrame
)
from PySide6.QtCore import Signal
from ui.theme import COLORS
from ui.widgets import Card, RelayButton
from ui.power_knob import PowerControl


class RelayPanel(Card):
    relay_changed = Signal(str, bool)   # (relay_id, active)
    power_changed = Signal(int)         # PWM value 0–100

    RELAY_DEFINITIONS = [
        ("relay_main",   "Main Power"),      # Gate 1 — must arm before heater
        ("relay_heater", "Heater Element"),  # Gate 2 — only works when Gate 1 is ON
    ]

    def __init__(self, parent=None):
        super().__init__(parent, accent_color=COLORS["accent_green"])
        self._buttons: dict[str, RelayButton] = {}
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 14, 18, 14)
        layout.setSpacing(10)

        # Header
        header = QHBoxLayout()
        title = QLabel("RELAY CONTROLS")
        title.setStyleSheet(
            f"font-size: 10px; letter-spacing: 3px; "
            f"color: {COLORS['text_muted']}; font-weight: bold;"
        )
        header.addWidget(title)
        header.addStretch()

        all_off_btn = QPushButton("ALL OFF")
        all_off_btn.setFixedHeight(26)
        all_off_btn.setStyleSheet(f"""
            QPushButton {{
                background: transparent;
                border: 1px solid {COLORS['accent_red']};
                color: {COLORS['accent_red']};
                border-radius: 4px;
                font-size: 10px; letter-spacing: 1px;
                padding: 2px 10px;
            }}
            QPushButton:hover {{
                background: {COLORS['accent_red']};
                color: {COLORS['bg_primary']};
            }}
        """)
        all_off_btn.clicked.connect(self._on_all_off)
        header.addWidget(all_off_btn)
        layout.addLayout(header)

        # Relay toggle buttons
        for relay_id, label in self.RELAY_DEFINITIONS:
            btn = RelayButton(relay_id, label)
            btn.toggled.connect(self._on_relay_toggled)
            layout.addWidget(btn)
            self._buttons[relay_id] = btn

        # Heater starts locked — Gate 1 (Main Power) must be armed first
        if "relay_heater" in self._buttons:
            self._buttons["relay_heater"].setEnabled(False)

        # Divider
        sep = QFrame()
        sep.setFrameShape(QFrame.HLine)
        sep.setStyleSheet(f"color: {COLORS['border']}; margin: 4px 0px;")
        layout.addWidget(sep)

        # Power knob
        self.power_control = PowerControl()
        self.power_control.power_changed.connect(self._on_power_changed)
        self.power_control.relay_changed.connect(self._on_power_relay_toggled)
        layout.addWidget(self.power_control)

    def _on_relay_toggled(self, relay_id: str, active: bool):
        if relay_id == "relay_main":
            heater_btn = self._buttons.get("relay_heater")
            if active:
                # Gate 1 ON → unlock the heater button
                if heater_btn:
                    heater_btn.setEnabled(True)
            else:
                # Gate 1 OFF → force heater OFF and lock the button
                if heater_btn:
                    heater_btn.set_state(False)
                    heater_btn.setEnabled(False)
                self.power_control.set_enabled(False)
                self.relay_changed.emit("relay_heater", False)

        if relay_id == "relay_heater":
            self.power_control.set_enabled(active)

        self.relay_changed.emit(relay_id, active)

    def _on_power_relay_toggled(self, active: bool):
        # Respect the two-gate rule: power knob can't enable heater
        # unless the Main Power relay (Gate 1) is already armed.
        main_btn = self._buttons.get("relay_main")
        if active and main_btn and not main_btn._active:
            return  # Gate 1 not armed — block the attempt silently
        if "relay_heater" in self._buttons:
            self._buttons["relay_heater"].set_state(active)
        self.relay_changed.emit("relay_heater", active)

    def _on_power_changed(self, value: int):
        self.power_changed.emit(value)

    def _on_all_off(self):
        for btn in self._buttons.values():
            btn.set_state(False)
        self.power_control.set_enabled(False)
        for relay_id in self._buttons:
            self.relay_changed.emit(relay_id, False)
        self.power_changed.emit(0)

    def set_relay_state(self, relay_id: str, active: bool):
        if relay_id in self._buttons:
            self._buttons[relay_id].set_state(active)
        # FIX: mirror the two-gate cascade that _on_relay_toggled() performs for
        # user clicks.  Without this, external callers (cooking-mode start/stop,
        # controller ACKs) can leave the heater button locked/unlocked inconsistently.
        if relay_id == "relay_main":
            heater_btn = self._buttons.get("relay_heater")
            if active:
                if heater_btn:
                    heater_btn.setEnabled(True)         # Gate 1 ON → unlock heater
            else:
                if heater_btn:
                    heater_btn.set_state(False)
                    heater_btn.setEnabled(False)        # Gate 1 OFF → lock & kill heater
                self.power_control.set_enabled(False)
        if relay_id == "relay_heater":
            self.power_control.set_enabled(active)

    def set_power_level(self, value: int):
        self.power_control.set_power(value)

    def emergency_off(self):
        """
        FIX #4: blockSignals() on a QWidget does NOT propagate to its children.
        We must silence each child individually so relay_changed / power_changed
        cannot fire during emergency off and re-trigger the fault loop.
        """
        for btn in self._buttons.values():
            btn.blockSignals(True)
        self.power_control.blockSignals(True)

        for btn in self._buttons.values():
            btn.set_state(False)
        self.power_control.set_enabled(False)

        # Lock heater button — operator must re-arm Main Power first
        if "relay_heater" in self._buttons:
            self._buttons["relay_heater"].setEnabled(False)

        for btn in self._buttons.values():
            btn.blockSignals(False)
        self.power_control.blockSignals(False)