"""
ui/widgets.py
Reusable base widgets: Card, SensorCard, StatusBadge, RelayButton, LogEntry
Shared across all panels — import from here, not from main_dashboard.
"""

from PySide6.QtWidgets import (
    QFrame, QVBoxLayout, QHBoxLayout, QLabel, QProgressBar, QSizePolicy
)
from PySide6.QtCore import Qt, Signal
from ui.theme import COLORS


# ─────────────────────────────────────────────
#  BASE CARD
# ─────────────────────────────────────────────
class Card(QFrame):
    def __init__(self, parent=None, accent_color=None):
        super().__init__(parent)
        self.accent_color = accent_color or COLORS["border_accent"]
        self.setObjectName("Card")
        self.setStyleSheet(f"""
            QFrame#Card {{
                background: {COLORS['bg_card']};
                border: 1px solid {COLORS['border']};
                border-left: 3px solid {self.accent_color};
                border-radius: 10px;
            }}
        """)


# ─────────────────────────────────────────────
#  SENSOR CARD
# ─────────────────────────────────────────────
class SensorCard(Card):
    def __init__(self, title, unit, icon_text, accent_color, parent=None):
        super().__init__(parent, accent_color)
        self.accent_color = accent_color
        self.setMinimumHeight(130)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 14, 18, 14)
        layout.setSpacing(4)

        # Header row
        header = QHBoxLayout()
        icon_lbl = QLabel(icon_text)
        icon_lbl.setStyleSheet(f"font-size: 18px; color: {accent_color};")
        title_lbl = QLabel(title.upper())
        title_lbl.setStyleSheet(f"""
            font-size: 10px; letter-spacing: 2px;
            color: {COLORS['text_secondary']}; font-weight: bold;
        """)
        header.addWidget(icon_lbl)
        header.addWidget(title_lbl)
        header.addStretch()
        layout.addLayout(header)

        # Value
        self.value_lbl = QLabel("--")
        self.value_lbl.setStyleSheet(f"""
            font-size: 36px; font-weight: bold;
            color: {COLORS['text_primary']}; letter-spacing: -1px;
        """)
        layout.addWidget(self.value_lbl)

        # Unit + delta
        bottom = QHBoxLayout()
        self.unit_lbl = QLabel(unit)
        self.unit_lbl.setStyleSheet(f"font-size: 20px; color: {COLORS['accent_red']};")
        self.delta_lbl = QLabel("↔ --")
        self.delta_lbl.setStyleSheet(f"font-size: 11px; color: {COLORS['text_muted']};")
        bottom.addWidget(self.unit_lbl)
        bottom.addStretch()
        bottom.addWidget(self.delta_lbl)
        layout.addLayout(bottom)

        # Progress bar
        self.bar = QProgressBar()
        self.bar.setFixedHeight(5)
        self.bar.setRange(0, 100)
        self.bar.setValue(0)
        self.bar.setTextVisible(False)
        self.bar.setStyleSheet(f"""
            QProgressBar {{ background: {COLORS['bg_secondary']}; border-radius: 2px; }}
            QProgressBar::chunk {{ border-radius: 2px; background: {accent_color}; }}
        """)
        layout.addWidget(self.bar)

    def update_value(self, value, unit=None, bar_pct=None, delta=None):
        self.value_lbl.setText(str(value))
        if unit:
            self.unit_lbl.setText(unit)
        if bar_pct is not None:
            self.bar.setValue(int(bar_pct))
        if delta is not None:
            arrow = "↑" if delta > 0 else ("↓" if delta < 0 else "↔")
            color = (COLORS["accent_green"] if delta > 0
                     else COLORS["accent_red"] if delta < 0
                     else COLORS["text_muted"])
            self.delta_lbl.setText(f"{arrow} {abs(delta):.1f}")
            self.delta_lbl.setStyleSheet(f"font-size: 11px; color: {color};")


# ─────────────────────────────────────────────
#  STATUS BADGE
# ─────────────────────────────────────────────
class StatusBadge(QLabel):
    STATE_COLORS = {
        "BOOTING":      COLORS["accent_yellow"],
        "IDLE":         COLORS["accent_blue"],
        "RUNNING":      COLORS["accent_green"],
        "FAULT":        COLORS["accent_red"],
        "STOPPING":     COLORS["accent_orange"],
        "DISCONNECTED": COLORS["text_muted"],
    }

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAlignment(Qt.AlignCenter)
        self.setFixedHeight(28)
        self.setMinimumWidth(110)
        self.set_state("DISCONNECTED")

    def set_state(self, state: str):
        color = self.STATE_COLORS.get(state, COLORS["text_muted"])
        self.setText(f"● {state}")
        self.setStyleSheet(f"""
            QLabel {{
                background: transparent;
                color: {color};
                font-size: 12px; font-weight: bold;
                letter-spacing: 1.5px;
                padding: 4px 12px;
                border: 1px solid {color};
                border-radius: 14px;
            }}
        """)


# ─────────────────────────────────────────────
#  RELAY TOGGLE BUTTON
# ─────────────────────────────────────────────
class RelayButton(QFrame):
    toggled = Signal(str, bool)

    def __init__(self, relay_id: str, label: str, parent=None):
        super().__init__(parent)
        self.relay_id = relay_id
        self._active = False
        self.setFixedHeight(56)
        self.setCursor(Qt.PointingHandCursor)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(14, 8, 14, 8)

        self.icon_lbl = QLabel("○")
        self.icon_lbl.setFixedWidth(22)
        self.icon_lbl.setStyleSheet(f"font-size: 16px; color: {COLORS['text_muted']};")

        self.name_lbl = QLabel(label)
        self.name_lbl.setStyleSheet(f"font-size: 13px; color: {COLORS['text_secondary']};")

        self.state_lbl = QLabel("OFF")
        self.state_lbl.setStyleSheet(
            f"font-size: 11px; font-weight: bold; color: {COLORS['text_muted']}; letter-spacing: 1px;"
        )
        self.state_lbl.setAlignment(Qt.AlignRight | Qt.AlignVCenter)

        layout.addWidget(self.icon_lbl)
        layout.addWidget(self.name_lbl)
        layout.addStretch()
        layout.addWidget(self.state_lbl)
        self._update_style()

    def mousePressEvent(self, event):
        self._active = not self._active
        self._update_style()
        self.toggled.emit(self.relay_id, self._active)

    def set_state(self, active: bool):
        self._active = active
        self._update_style()

    def _update_style(self):
        if self._active:
            border_color = COLORS["accent_green"]
            icon_color   = COLORS["accent_green"]
            text_color   = COLORS["text_primary"]
            state_color  = COLORS["accent_green"]
            bg           = "#1A2B20"
            self.icon_lbl.setText("●")
            self.state_lbl.setText("ON")
        else:
            border_color = COLORS["border"]
            icon_color   = COLORS["text_muted"]
            text_color   = COLORS["text_secondary"]
            state_color  = COLORS["text_muted"]
            bg           = COLORS["bg_card"]
            self.icon_lbl.setText("○")
            self.state_lbl.setText("OFF")

        self.setStyleSheet(f"""
            QFrame {{
                background: {bg};
                border: 1px solid {border_color};
                border-radius: 8px;
            }}
            QFrame:hover {{ border-color: {COLORS['accent_blue']}; }}
        """)
        self.icon_lbl.setStyleSheet(f"font-size: 16px; color: {icon_color};")
        self.name_lbl.setStyleSheet(f"font-size: 13px; color: {text_color};")
        self.state_lbl.setStyleSheet(
            f"font-size: 11px; font-weight: bold; color: {state_color}; letter-spacing: 1px;"
        )


# ─────────────────────────────────────────────
#  LOG ENTRY ROW
# ─────────────────────────────────────────────
class LogEntry(QFrame):
    LEVEL_STYLES = {
        "INFO":    (COLORS["accent_blue"],   "INFO "),
        "WARNING": (COLORS["accent_yellow"], "WARN "),
        "ERROR":   (COLORS["accent_red"],    "ERR  "),
        "OK":      (COLORS["accent_green"],  "OK   "),
        "FAULT":   (COLORS["accent_red"],    "FAULT"),
    }

    def __init__(self, timestamp: str, level: str, message: str, parent=None):
        super().__init__(parent)
        color, tag = self.LEVEL_STYLES.get(level, (COLORS["text_muted"], "LOG  "))

        layout = QHBoxLayout(self)
        layout.setContentsMargins(10, 4, 10, 4)
        layout.setSpacing(10)

        ts_lbl = QLabel(timestamp)
        ts_lbl.setFixedWidth(78)
        ts_lbl.setStyleSheet(f"font-size: 10px; color: {COLORS['text_muted']}; font-family: monospace;")

        tag_lbl = QLabel(tag)
        tag_lbl.setFixedWidth(40)
        tag_lbl.setStyleSheet(
            f"font-size: 10px; color: {color}; font-weight: bold; font-family: monospace;"
        )

        msg_lbl = QLabel(message)
        msg_lbl.setStyleSheet(
            f"font-size: 11px; color: {COLORS['text_secondary']}; font-family: monospace;"
        )
        msg_lbl.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)

        layout.addWidget(ts_lbl)
        layout.addWidget(tag_lbl)
        layout.addWidget(msg_lbl)

        self.setStyleSheet(f"""
            QFrame {{ background: transparent; border-bottom: 1px solid {COLORS['border']}; }}
        """)