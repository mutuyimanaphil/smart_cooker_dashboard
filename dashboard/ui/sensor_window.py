"""
ui/sensor_window.py
SensorGrid panel — live sensor readings.

Cards displayed:
  Temperature · Voltage (static 240V) · Current (static 9A) · Power

Called by MainDashboard; updated via update_sensors().
"""

from PySide6.QtWidgets import QWidget, QGridLayout, QLabel
from ui.theme import COLORS
from ui.widgets import SensorCard


class SensorGrid(QWidget):
    """Live sensor reading cards (temperature, voltage, current, power)."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setStyleSheet("background: transparent;")
        self._build_ui()

    def _build_ui(self):
        grid = QGridLayout(self)
        grid.setSpacing(12)
        grid.setContentsMargins(0, 0, 0, 0)

        section_lbl = QLabel("SENSOR READINGS")
        section_lbl.setStyleSheet(
            f"font-size: 10px; letter-spacing: 3px; "
            f"color: {COLORS['text_muted']}; font-weight: bold;"
        )
        grid.addWidget(section_lbl, 0, 0, 1, 2)

        # ── Sensor cards ──────────────────────────────────────────────────
        self.temp_card    = SensorCard("Temperature", "°C", "🌡", COLORS["accent_orange"])
        self.voltage_card = SensorCard("Voltage",     "V",  "⚡", COLORS["accent_yellow"])
        self.current_card = SensorCard("Current",     "A",  "〜", COLORS["accent_cyan"])
        self.power_card   = SensorCard("Power",       "W",  "◈",  COLORS["accent_blue"])

        grid.addWidget(self.temp_card,    1, 0)
        grid.addWidget(self.voltage_card, 1, 1)
        grid.addWidget(self.current_card, 2, 0)
        grid.addWidget(self.power_card,   2, 1)

    # ── Public API ────────────────────────────────────────────────────────

    def update_sensors(self, temperature=None, voltage=None, current=None,
                       power=None):
        """
        Update one or more sensor cards.
        Voltage and current are always static (240 V / 9 A).
        """
        if temperature is not None:
            # Scale bar: 0–200 °C covers the full firmware safety range
            pct = min(100, max(0, temperature / 200 * 100, ))
            self.temp_card.update_value(f"{temperature:.1f}", "°C", pct)

        if voltage is not None:
            # Voltage is always 240 V; bar fills at rated value
            pct = min(100, max(0, voltage / 250 * 100))
            self.voltage_card.update_value(f"{voltage:.0f}", "V", pct)

        if current is not None:
            # Current is always 9 A; bar fills at rated value
            pct = min(100, max(0, current / 15 * 100))
            self.current_card.update_value(f"{current:.1f}", "A", pct)

        if power is not None:
            # 2160 W = 240 × 9 (100% duty at rated values)
            pct = min(100, max(0, power / 2160 * 100))
            self.power_card.update_value(f"{power:.0f}", "W", pct)