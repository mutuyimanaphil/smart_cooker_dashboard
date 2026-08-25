"""
ui/device_window.py
DeviceStatus panel — shows serial port info, uptime, last packet time, error count.
Maps to flowchart: Arduino Validates Command → Safety Conditions → Device Status display.
"""

from PySide6.QtWidgets import QVBoxLayout, QHBoxLayout, QLabel, QFrame
from ui.theme import COLORS
from ui.widgets import Card


class DeviceStatus(Card):
    """
    Panel showing live device/connection metadata.
    Updated via update_status() called by the controller.
    """

    _ROWS = [
        ("Port",        "port_val",    "--"),
        ("Baud Rate",   "baud_val",    "--"),
        ("Uptime",      "uptime_val",  "00:00:00"),
        ("Last Packet", "lastpkt_val", "--"),
        ("Errors",      "errors_val",  "0"),
    ]

    def __init__(self, parent=None):
        super().__init__(parent, accent_color=COLORS["accent_blue"])
        self._labels: dict[str, QLabel] = {}
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 14, 18, 14)
        layout.setSpacing(10)

        title = QLabel("DEVICE STATUS")
        title.setStyleSheet(
            f"font-size: 10px; letter-spacing: 3px; "
            f"color: {COLORS['text_muted']}; font-weight: bold;"
        )
        layout.addWidget(title)

        for label_text, attr, default in self._ROWS:
            row = QHBoxLayout()

            lbl = QLabel(label_text)
            lbl.setStyleSheet(f"font-size: 12px; color: {COLORS['text_secondary']};")

            val = QLabel(default)
            val.setStyleSheet(
                f"font-size: 12px; color: {COLORS['text_primary']}; font-weight: bold;"
            )

            row.addWidget(lbl)
            row.addStretch()
            row.addWidget(val)

            sep = QFrame()
            sep.setFrameShape(QFrame.HLine)
            sep.setStyleSheet(f"color: {COLORS['border']};")

            layout.addLayout(row)
            layout.addWidget(sep)
            self._labels[attr] = val

    # ── Public API ─────────────────────────────────────────────────────────
    def update_status(self, port=None, baud=None, uptime=None,
                      last_packet=None, errors=None):
        """
        Update any device status field.
        Maps to flowchart: Send command to Arduino → Arduino Validates Command.
        """
        mapping = {
            "port_val":    port,
            "baud_val":    baud,
            "uptime_val":  uptime,
            "lastpkt_val": last_packet,
            "errors_val":  errors,
        }
        for key, val in mapping.items():
            if val is not None:
                self._labels[key].setText(str(val))

    def increment_errors(self):
        """Convenience: increment the error counter by 1."""
        current = int(self._labels["errors_val"].text())
        self._labels["errors_val"].setText(str(current + 1))
        self._labels["errors_val"].setStyleSheet(
            f"font-size: 12px; color: {COLORS['accent_red']}; font-weight: bold;"
        )