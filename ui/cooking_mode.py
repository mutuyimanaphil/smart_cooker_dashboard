from __future__ import annotations   # enables str | None syntax on Python 3.9

"""
ui/cooking_mode.py
CookingModePanel — food category selector with auto-timer.

v2.6: power is no longer chosen by the dashboard. Each mode maps to a firmware
temperature band; the firmware modulates the SSR duty cycle automatically
(100% at the band start → 15% at the band end, with a 60 s soft start). The
cards therefore show the target band, not a power percentage.

Modes (keys match firmware tokens LOW / MEDIUM / HIGH):
  HIGH   → 70–100 °C band, 60 min timer  → auto OFF
  MEDIUM → 40–60 °C  band, 45 min timer  → auto OFF
  LOW    → 20–30 °C  band, 15 min timer  → auto OFF

Signals:
  mode_started(mode, target_temp, duration_secs)  → controller starts cooking
  mode_finished(mode)                              → timer elapsed, auto OFF
  mode_cancelled()                                 → user stopped manually
"""

import math
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QFrame, QSizePolicy
)
from PySide6.QtCore import Qt, Signal, QTimer
from PySide6.QtGui import QPainter, QPen, QColor, QFont, QBrush
from ui.theme import COLORS


# ─────────────────────────────────────────────────────────────────────────────
#  COOKING MODE DEFINITIONS  (keys match firmware SET_MODE_* tokens)
# ─────────────────────────────────────────────────────────────────────────────
COOKING_MODES = {
    "HIGH": {
        "label":       "HIGH",
        "emoji":       "🔥",
        "duration":    60 * 60,        # seconds
        "band":        "70–100 °C",
        "target_temp": 100,            # shown in the card badge as "100°"
        "description": "Auto · 70–100 °C · 60 min",
        "color":       COLORS["accent_red"],
        "examples":    "Beef, Pork, Whole Chicken",
    },
    "MEDIUM": {
        "label":       "MEDIUM",
        "emoji":       "🍲",
        "duration":    45 * 60,
        "band":        "40–60 °C",
        "target_temp": 60,
        "description": "Auto · 40–60 °C · 45 min",
        "color":       COLORS["accent_orange"],
        "examples":    "Fish, Vegetables, Rice",
    },
    "LOW": {
        "label":       "LOW",
        "emoji":       "🌿",
        "duration":    15 * 60,
        "band":        "20–30 °C",
        "target_temp": 30,
        "description": "Auto · 20–30 °C · 15 min",
        "color":       COLORS["accent_green"],
        "examples":    "Eggs, Soup, Reheat",
    },
}


# ─────────────────────────────────────────────────────────────────────────────
#  CIRCULAR COUNTDOWN TIMER WIDGET
# ─────────────────────────────────────────────────────────────────────────────
class CountdownRing(QWidget):
    """Circular progress ring showing remaining time."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(110, 110)
        self._total    = 1
        self._remaining = 0
        self._color    = QColor(COLORS["accent_cyan"])
        self.setStyleSheet("background: transparent;")

    def set_mode(self, total_secs: int, color: str):
        self._total     = total_secs
        self._remaining = total_secs
        self._color     = QColor(color)
        self.update()

    def set_remaining(self, secs: int):
        self._remaining = max(0, secs)
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)

        cx, cy = self.width() / 2, self.height() / 2
        r = min(cx, cy) - 10

        # Background ring
        p.setPen(QPen(QColor(COLORS["border_accent"]), 8, Qt.SolidLine, Qt.RoundCap))
        p.setBrush(Qt.NoBrush)
        p.drawEllipse(int(cx - r), int(cy - r), int(r * 2), int(r * 2))

        # Progress arc
        if self._total > 0:
            pct = self._remaining / self._total
            span = int(pct * 360 * 16)
            pen = QPen(self._color, 8, Qt.SolidLine, Qt.RoundCap)
            p.setPen(pen)
            p.drawArc(int(cx - r), int(cy - r), int(r * 2), int(r * 2),
                      90 * 16, span)

        # Time text
        mins = self._remaining // 60
        secs = self._remaining % 60
        p.setPen(QPen(QColor(COLORS["text_primary"])))
        p.setFont(QFont("Consolas", 16, QFont.Bold))
        p.drawText(int(cx - 35), int(cy - 10), 70, 24,
                   Qt.AlignCenter, f"{mins:02d}:{secs:02d}")

        # "remaining" label
        p.setPen(QPen(QColor(COLORS["text_muted"])))
        p.setFont(QFont("Consolas", 7))
        p.drawText(int(cx - 35), int(cy + 10), 70, 16,
                   Qt.AlignCenter, "remaining")
        p.end()


# ─────────────────────────────────────────────────────────────────────────────
#  MODE CARD BUTTON
# ─────────────────────────────────────────────────────────────────────────────
class ModeCard(QFrame):
    """Clickable card for a single cooking mode."""

    clicked = Signal(str)   # emits mode key e.g. "HARD"

    def __init__(self, mode_key: str, cfg: dict, parent=None):
        super().__init__(parent)
        self.mode_key  = mode_key
        self.cfg       = cfg
        self._selected = False
        self._active   = False
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedHeight(72)
        self._build_ui()
        self._refresh_style()

    def _build_ui(self):
        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 8, 12, 8)
        layout.setSpacing(10)

        # Emoji icon
        self._icon = QLabel(self.cfg["emoji"])
        self._icon.setFixedWidth(28)
        self._icon.setStyleSheet("font-size: 22px; background: transparent;")
        layout.addWidget(self._icon)

        # Text block
        text_col = QVBoxLayout()
        text_col.setSpacing(2)

        self._title = QLabel(self.cfg["label"])
        self._title.setStyleSheet(
            f"font-size: 13px; font-weight: bold; "
            f"color: {self.cfg['color']}; letter-spacing: 1px;"
        )

        self._desc = QLabel(self.cfg["description"])
        self._desc.setStyleSheet(
            f"font-size: 10px; color: {COLORS['text_secondary']};"
        )

        self._examples = QLabel(self.cfg["examples"])
        self._examples.setStyleSheet(
            f"font-size: 9px; color: {COLORS['text_muted']}; font-style: italic;"
        )

        text_col.addWidget(self._title)
        text_col.addWidget(self._desc)
        text_col.addWidget(self._examples)
        layout.addLayout(text_col)
        layout.addStretch()

        # Target-temperature badge (firmware modulates power to hold the band)
        self._power_lbl = QLabel(f"{self.cfg['target_temp']}°")
        self._power_lbl.setAlignment(Qt.AlignCenter)
        self._power_lbl.setFixedSize(42, 42)
        self._power_lbl.setStyleSheet(f"""
            font-size: 13px; font-weight: bold;
            color: {self.cfg['color']};
            border: 2px solid {self.cfg['color']};
            border-radius: 21px;
            background: transparent;
        """)
        layout.addWidget(self._power_lbl)

    def set_selected(self, selected: bool, active: bool = False):
        self._selected = selected
        self._active   = active
        self._refresh_style()

    def _refresh_style(self):
        if self._active:
            bg     = f"background: {self.cfg['color']}18;"
            border = f"border: 2px solid {self.cfg['color']};"
        elif self._selected:
            bg     = f"background: {COLORS['bg_card_hover']};"
            border = f"border: 1px solid {self.cfg['color']};"
        else:
            bg     = f"background: {COLORS['bg_card']};"
            border = f"border: 1px solid {COLORS['border']};"

        self.setStyleSheet(f"""
            QFrame {{
                {bg} {border}
                border-radius: 8px;
            }}
            QFrame:hover {{
                border: 1px solid {self.cfg['color']};
                background: {COLORS['bg_card_hover']};
            }}
        """)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.clicked.emit(self.mode_key)


# ─────────────────────────────────────────────────────────────────────────────
#  MAIN COOKING MODE PANEL
# ─────────────────────────────────────────────────────────────────────────────
class CookingModePanel(QFrame):
    """
    Full cooking mode panel:
      - 3 mode cards (HARD / MEDIUM / LOW)
      - START / STOP button
      - Circular countdown timer
      - Auto-OFF when timer reaches zero
      - Emits signals for controller integration
    """

    mode_started   = Signal(str, int, int)   # (mode, target_temp, duration_secs)
    mode_finished  = Signal(str)             # (mode) — timer elapsed
    mode_cancelled = Signal()               # user pressed STOP
    power_override = Signal(int)            # reserved (manual MODE_OFF only)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("CookingCard")
        self.setStyleSheet(f"""
            QFrame#CookingCard {{
                background: {COLORS['bg_card']};
                border: 1px solid {COLORS['border']};
                border-left: 3px solid {COLORS['accent_orange']};
                border-radius: 10px;
            }}
        """)

        self._selected_mode: str | None = None
        self._running       = False
        self._remaining     = 0
        self._total         = 0
        self._current_mode_key: str | None = None

        self._timer = QTimer(self)
        self._timer.setInterval(1000)
        self._timer.timeout.connect(self._tick)

        self._build_ui()

    # ── UI ────────────────────────────────────────────────────────────────
    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(14, 10, 14, 10)
        root.setSpacing(8)

        # Section title
        title_row = QHBoxLayout()
        title = QLabel("COOKING MODE")
        title.setStyleSheet(
            f"font-size: 10px; letter-spacing: 3px; "
            f"color: {COLORS['text_muted']}; font-weight: bold;"
        )
        title_row.addWidget(title)
        title_row.addStretch()

        self._status_lbl = QLabel("SELECT A MODE")
        self._status_lbl.setStyleSheet(
            f"font-size: 10px; color: {COLORS['text_muted']}; letter-spacing: 1px;"
        )
        title_row.addWidget(self._status_lbl)
        root.addLayout(title_row)

        # Mode cards
        self._mode_cards: dict[str, ModeCard] = {}
        for key, cfg in COOKING_MODES.items():
            card = ModeCard(key, cfg)
            card.clicked.connect(self._on_mode_selected)
            root.addWidget(card)
            self._mode_cards[key] = card

        # Divider
        sep = QFrame()
        sep.setFrameShape(QFrame.HLine)
        sep.setStyleSheet(f"color: {COLORS['border']};")
        root.addWidget(sep)

        # Bottom row: countdown ring + start/stop controls
        bottom = QHBoxLayout()
        bottom.setSpacing(12)

        # Countdown ring
        self._ring = CountdownRing()
        self._ring.setFixedSize(110, 110)
        bottom.addWidget(self._ring)

        # Right side of bottom: info + buttons
        ctrl_col = QVBoxLayout()
        ctrl_col.setSpacing(8)

        self._mode_name_lbl = QLabel("No mode selected")
        self._mode_name_lbl.setStyleSheet(
            f"font-size: 14px; font-weight: bold; color: {COLORS['text_primary']};"
        )
        ctrl_col.addWidget(self._mode_name_lbl)

        self._mode_info_lbl = QLabel("Choose HIGH, MEDIUM, or LOW\nthen press START")
        self._mode_info_lbl.setStyleSheet(
            f"font-size: 11px; color: {COLORS['text_secondary']}; line-height: 160%;"
        )
        ctrl_col.addWidget(self._mode_info_lbl)

        ctrl_col.addStretch()

        # START / STOP button
        self._start_btn = QPushButton("▶  START")
        self._start_btn.setFixedHeight(32)
        self._start_btn.setEnabled(False)
        self._start_btn.setStyleSheet(self._start_btn_style(False, False))
        self._start_btn.clicked.connect(self._on_start_stop)
        ctrl_col.addWidget(self._start_btn)

        bottom.addLayout(ctrl_col)
        root.addLayout(bottom)

    # ── Mode selection ────────────────────────────────────────────────────
    def _on_mode_selected(self, key: str):
        if self._running:
            return   # don't allow switching while cooking

        self._selected_mode = key
        cfg = COOKING_MODES[key]

        for k, card in self._mode_cards.items():
            card.set_selected(k == key, active=False)

        self._ring.set_mode(cfg["duration"], cfg["color"])
        self._mode_name_lbl.setText(f"{cfg['emoji']}  {cfg['label']}")
        self._mode_name_lbl.setStyleSheet(
            f"font-size: 14px; font-weight: bold; color: {cfg['color']};"
        )
        mins = cfg["duration"] // 60
        self._mode_info_lbl.setText(
            f"Target: {cfg['band']}\n"
            f"Duration: {mins} minutes\n"
            f"Food: {cfg['examples']}"
        )
        self._start_btn.setEnabled(True)
        self._start_btn.setStyleSheet(self._start_btn_style(True, False))
        self._status_lbl.setText("READY")
        self._status_lbl.setStyleSheet(
            f"font-size: 10px; color: {cfg['color']}; letter-spacing: 1px;"
        )

    # ── Start / Stop ──────────────────────────────────────────────────────
    def _on_start_stop(self):
        if self._running:
            self._stop_cooking(cancelled=True)
        else:
            self._start_cooking()

    def _start_cooking(self):
        if not self._selected_mode:
            return

        key = self._selected_mode
        cfg = COOKING_MODES[key]

        self._running          = True
        self._current_mode_key = key
        self._total            = cfg["duration"]
        self._remaining        = cfg["duration"]

        # Update UI
        for k, card in self._mode_cards.items():
            card.set_selected(k == key, active=(k == key))

        self._ring.set_mode(self._total, cfg["color"])
        self._start_btn.setText("■  STOP")
        self._start_btn.setStyleSheet(self._start_btn_style(True, True))
        self._status_lbl.setText("● COOKING")
        self._status_lbl.setStyleSheet(
            f"font-size: 10px; color: {cfg['color']}; "
            f"letter-spacing: 1px; font-weight: bold;"
        )

        self._timer.start()
        self.mode_started.emit(key, cfg["target_temp"], cfg["duration"])

    def _stop_cooking(self, cancelled: bool = False, finished: bool = False):
        self._timer.stop()
        self._running = False
        key = self._current_mode_key

        # Reset UI
        for card in self._mode_cards.values():
            card.set_selected(False, active=False)

        self._start_btn.setText("▶  START")
        self._start_btn.setEnabled(bool(self._selected_mode))
        self._start_btn.setStyleSheet(
            self._start_btn_style(bool(self._selected_mode), False)
        )

        if finished:
            self._status_lbl.setText("✓ DONE")
            self._status_lbl.setStyleSheet(
                f"font-size: 10px; color: {COLORS['accent_green']}; "
                f"letter-spacing: 1px; font-weight: bold;"
            )
            self._mode_info_lbl.setText(
                f"Cooking complete!\nPress START to cook again."
            )
            self._ring.set_remaining(0)
            self.mode_finished.emit(key)
        elif cancelled:
            self._status_lbl.setText("STOPPED")
            self._status_lbl.setStyleSheet(
                f"font-size: 10px; color: {COLORS['text_muted']}; letter-spacing: 1px;"
            )
            self.mode_cancelled.emit()

        self._current_mode_key = None

    # ── Countdown tick ────────────────────────────────────────────────────
    def _tick(self):
        self._remaining -= 1
        self._ring.set_remaining(self._remaining)

        cfg  = COOKING_MODES[self._current_mode_key]
        mins = self._remaining // 60
        secs = self._remaining % 60
        self._mode_info_lbl.setText(
            f"Target: {cfg['band']}\n"
            f"Remaining: {mins}m {secs:02d}s\n"
            f"Food: {cfg['examples']}"
        )

        if self._remaining <= 0:
            self._stop_cooking(finished=True)

    # ── Style helpers ─────────────────────────────────────────────────────
    def _start_btn_style(self, enabled: bool, running: bool) -> str:
        if running:
            return f"""
                QPushButton {{
                    background: {COLORS['accent_red']}22;
                    border: 2px solid {COLORS['accent_red']};
                    color: {COLORS['accent_red']};
                    border-radius: 6px;
                    font-size: 12px; font-weight: bold; letter-spacing: 2px;
                    padding: 8px;
                }}
                QPushButton:hover {{
                    background: {COLORS['accent_red']};
                    color: {COLORS['bg_primary']};
                }}
            """
        elif enabled:
            return f"""
                QPushButton {{
                    background: {COLORS['accent_green']}22;
                    border: 2px solid {COLORS['accent_green']};
                    color: {COLORS['accent_green']};
                    border-radius: 6px;
                    font-size: 12px; font-weight: bold; letter-spacing: 2px;
                    padding: 8px;
                }}
                QPushButton:hover {{
                    background: {COLORS['accent_green']};
                    color: {COLORS['bg_primary']};
                }}
            """
        else:
            return f"""
                QPushButton {{
                    background: transparent;
                    border: 1px solid {COLORS['border_accent']};
                    color: {COLORS['text_muted']};
                    border-radius: 6px;
                    font-size: 12px; letter-spacing: 2px;
                    padding: 8px;
                }}
            """

    # ── Public API (called by controller / dashboard) ─────────────────────
    def is_running(self) -> bool:
        return self._running

    def get_current_mode(self) -> str | None:
        return self._current_mode_key

    def force_stop(self):
        """Called by controller on fault — immediately stop without signal."""
        self._timer.stop()
        self._running = False
        self._current_mode_key = None
        for card in self._mode_cards.values():
            card.set_selected(False, active=False)
        self._start_btn.setText("▶  START")
        self._start_btn.setStyleSheet(self._start_btn_style(False, False))
        self._status_lbl.setText("FAULT STOP")
        self._status_lbl.setStyleSheet(
            f"font-size: 10px; color: {COLORS['accent_red']}; "
            f"letter-spacing: 1px; font-weight: bold;"
        )
        self._ring.set_remaining(0)