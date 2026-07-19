"""
ui/power_knob.py
PowerKnob — circular drag knob for controlling heater power (0–100%).
Sends PWM value to Arduino via power_changed(value) signal.
Mouse drag up/down or scroll wheel to adjust.
"""

import math
from PySide6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QLabel, QSizePolicy
from PySide6.QtCore import Qt, Signal, QPoint, QRect
from PySide6.QtGui import (
    QPainter, QPen, QBrush, QColor, QConicalGradient,
    QRadialGradient, QFont, QPainterPath
)
from ui.theme import COLORS


class KnobWidget(QWidget):
    """
    The actual circular knob that the user drags.
    Range: 0–100. Emits value_changed(int) on every change.
    """

    value_changed = Signal(int)

    # Knob arc goes from 225° (min) clockwise to 315° (max) — 270° sweep
    START_ANGLE = 225
    SWEEP       = 270

    def __init__(self, parent=None):
        super().__init__(parent)
        self._value      = 0
        self._dragging   = False
        self._last_y     = 0
        self._min        = 0
        self._max        = 100

        self.setFixedSize(160, 160)
        self.setCursor(Qt.SizeVerCursor)
        self.setToolTip("Drag up/down or scroll to adjust power")

    # ── Value ──────────────────────────────────────────────────────────────
    @property
    def value(self) -> int:
        return self._value

    def set_value(self, v: int, emit: bool = True):
        v = max(self._min, min(self._max, int(v)))
        if v != self._value:
            self._value = v
            self.update()
            if emit:
                self.value_changed.emit(v)

    # ── Painting ───────────────────────────────────────────────────────────
    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)

        cx, cy = self.width() / 2, self.height() / 2
        r      = min(cx, cy) - 14

        # ── Background circle ──────────────────────────────────────────────
        grad = QRadialGradient(cx, cy, r)
        grad.setColorAt(0.0, QColor("#1C2235"))
        grad.setColorAt(0.7, QColor("#141720"))
        grad.setColorAt(1.0, QColor("#0D0F14"))
        p.setPen(Qt.NoPen)
        p.setBrush(QBrush(grad))
        p.drawEllipse(QRect(int(cx - r), int(cy - r), int(r * 2), int(r * 2)))

        # ── Outer ring (track) ─────────────────────────────────────────────
        track_pen = QPen(QColor(COLORS["border_accent"]), 7, Qt.SolidLine, Qt.RoundCap)
        p.setPen(track_pen)
        p.setBrush(Qt.NoBrush)
        p.drawArc(
            QRect(int(cx - r + 4), int(cy - r + 4), int((r - 4) * 2), int((r - 4) * 2)),
            int((180 - self.START_ANGLE + 90) * 16),
            int(-self.SWEEP * 16),
        )

        # ── Colored arc (filled portion) ───────────────────────────────────
        pct         = self._value / self._max
        filled_deg  = pct * self.SWEEP

        if filled_deg > 0:
            # Color: green at low, yellow mid, red at high
            if pct < 0.5:
                r1 = int(pct * 2 * 255)
                arc_color = QColor(r1, 210, 80)
            else:
                g1 = int((1 - (pct - 0.5) * 2) * 210)
                arc_color = QColor(255, g1, 30)

            arc_pen = QPen(arc_color, 7, Qt.SolidLine, Qt.RoundCap)
            p.setPen(arc_pen)
            p.drawArc(
                QRect(int(cx - r + 4), int(cy - r + 4), int((r - 4) * 2), int((r - 4) * 2)),
                int((180 - self.START_ANGLE + 90) * 16),
                int(-filled_deg * 16),
            )

        # ── Tick marker (pointer line) ─────────────────────────────────────
        angle_deg = self.START_ANGLE + pct * self.SWEEP
        angle_rad = math.radians(angle_deg)
        inner_r   = r - 22
        outer_r   = r - 10
        x1 = cx - math.cos(math.radians(180 - angle_deg)) * inner_r
        y1 = cy - math.sin(math.radians(180 - angle_deg)) * inner_r
        x2 = cx - math.cos(math.radians(180 - angle_deg)) * outer_r
        y2 = cy - math.sin(math.radians(180 - angle_deg)) * outer_r
        tick_pen = QPen(QColor("white"), 3, Qt.SolidLine, Qt.RoundCap)
        p.setPen(tick_pen)
        p.drawLine(int(x1), int(y1), int(x2), int(y2))

        # ── Center value text ──────────────────────────────────────────────
        p.setPen(QPen(QColor(COLORS["text_primary"])))
        font = QFont("Consolas", 20, QFont.Bold)
        p.setFont(font)
        p.drawText(QRect(int(cx - 35), int(cy - 18), 70, 36),
                   Qt.AlignCenter, str(self._value))

        # ── "%" label ─────────────────────────────────────────────────────
        p.setPen(QPen(QColor(COLORS["text_muted"])))
        small_font = QFont("Consolas", 9)
        p.setFont(small_font)
        p.drawText(QRect(int(cx - 25), int(cy + 12), 50, 18),
                   Qt.AlignCenter, "% PWR")

        # ── MIN / MAX labels ───────────────────────────────────────────────
        p.setPen(QPen(QColor(COLORS["text_muted"])))
        tiny = QFont("Consolas", 7)
        p.setFont(tiny)
        p.drawText(QRect(int(cx - r - 2), int(cy + r - 18), 28, 16),
                   Qt.AlignCenter, "0")
        p.drawText(QRect(int(cx + r - 26), int(cy + r - 18), 28, 16),
                   Qt.AlignCenter, "100")

        p.end()

    # ── Mouse / scroll interaction ─────────────────────────────────────────
    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._dragging = True
            self._last_y   = event.position().y()

    def mouseMoveEvent(self, event):
        if self._dragging:
            delta = self._last_y - event.position().y()   # drag up = increase
            self._last_y = event.position().y()
            self.set_value(self._value + int(delta * 0.8))

    def mouseReleaseEvent(self, event):
        self._dragging = False

    def wheelEvent(self, event):
        delta = 1 if event.angleDelta().y() > 0 else -1
        self.set_value(self._value + delta)


# ─────────────────────────────────────────────────────────────────────────────
#  FULL POWER CONTROL WIDGET  (knob + presets + enable toggle)
# ─────────────────────────────────────────────────────────────────────────────
class PowerControl(QWidget):
    """
    Complete power control panel:
      - ON/OFF enable toggle
      - Circular PWM knob (0–100%)
      - Quick preset buttons: 25 / 50 / 75 / 100
      - Emits power_changed(int) when value changes and relay is ON
      - Emits relay_changed(bool) when toggled ON/OFF
    """

    power_changed = Signal(int)    # PWM value 0–100
    relay_changed = Signal(bool)   # heater ON / OFF

    PRESETS = [("LOW", 25), ("MED", 50), ("HIGH", 75), ("MAX", 100)]

    def __init__(self, parent=None):
        super().__init__(parent)
        self._enabled = False
        self.setStyleSheet("background: transparent;")
        self._build_ui()

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(10)

        # ── Header: label + ON/OFF toggle ────────────────────────────────
        header = QHBoxLayout()
        title = QLabel("POWER CONTROL")
        title.setStyleSheet(
            f"font-size: 10px; letter-spacing: 3px; "
            f"color: {COLORS['text_muted']}; font-weight: bold;"
        )
        header.addWidget(title)
        header.addStretch()

        self._toggle_btn = QPushButton("ENABLE")
        self._toggle_btn.setFixedSize(70, 26)
        self._toggle_btn.setCheckable(True)
        self._toggle_btn.setStyleSheet(self._toggle_style(False))
        self._toggle_btn.clicked.connect(self._on_toggle)
        header.addWidget(self._toggle_btn)
        root.addLayout(header)

        # ── Knob centered ────────────────────────────────────────────────
        knob_row = QHBoxLayout()
        knob_row.addStretch()
        self._knob = KnobWidget()
        self._knob.value_changed.connect(self._on_knob_changed)
        self._knob.setEnabled(False)   # disabled until relay ON
        self._knob.setStyleSheet("opacity: 0.4;")
        knob_row.addWidget(self._knob)
        knob_row.addStretch()
        root.addLayout(knob_row)

        # ── Preset buttons ────────────────────────────────────────────────
        preset_row = QHBoxLayout()
        preset_row.setSpacing(6)
        self._preset_btns = []
        for label, val in self.PRESETS:
            btn = QPushButton(label)
            btn.setFixedHeight(28)
            btn.setProperty("preset_val", val)
            btn.setStyleSheet(self._preset_style(False))
            btn.setEnabled(False)
            btn.clicked.connect(lambda _, v=val: self._on_preset(v))
            preset_row.addWidget(btn)
            self._preset_btns.append(btn)
        root.addLayout(preset_row)

        # ── Current wattage estimate ──────────────────────────────────────
        self._watt_lbl = QLabel("Estimated output:  -- W")
        self._watt_lbl.setAlignment(Qt.AlignCenter)
        self._watt_lbl.setStyleSheet(
            f"font-size: 11px; color: {COLORS['text_muted']};"
        )
        root.addWidget(self._watt_lbl)

    # ── Internal slots ────────────────────────────────────────────────────
    def _on_toggle(self, checked: bool):
        self._enabled = checked
        self._toggle_btn.setText("ON" if checked else "ENABLE")
        self._toggle_btn.setStyleSheet(self._toggle_style(checked))
        self._knob.setEnabled(checked)
        for btn in self._preset_btns:
            btn.setEnabled(checked)
        if not checked:
            self._knob.set_value(0, emit=False)
            self._watt_lbl.setText("Estimated output:  -- W")
        self.relay_changed.emit(checked)

    def _on_knob_changed(self, value: int):
        if self._enabled:
            self._update_watt_label(value)
            self._update_preset_highlight(value)
            self.power_changed.emit(value)

    def _on_preset(self, value: int):
        self._knob.set_value(value)

    def _update_watt_label(self, pct: int):
        # Assumes max heater power ~2000W — adjust to your hardware
        watts = int(pct / 100 * 2000)
        color = (COLORS["accent_green"] if pct <= 40
                 else COLORS["accent_yellow"] if pct <= 75
                 else COLORS["accent_red"])
        self._watt_lbl.setText(f"Estimated output:  ~{watts} W")
        self._watt_lbl.setStyleSheet(f"font-size: 11px; color: {color};")

    def _update_preset_highlight(self, value: int):
        for btn in self._preset_btns:
            active = btn.property("preset_val") == value
            btn.setStyleSheet(self._preset_style(active))

    # ── Style helpers ─────────────────────────────────────────────────────
    def _toggle_style(self, active: bool) -> str:
        if active:
            return f"""
                QPushButton {{
                    background: {COLORS['accent_green']};
                    border: 1px solid {COLORS['accent_green']};
                    color: {COLORS['bg_primary']};
                    border-radius: 4px;
                    font-size: 10px; font-weight: bold; letter-spacing: 1px;
                }}
            """
        return f"""
            QPushButton {{
                background: transparent;
                border: 1px solid {COLORS['border_accent']};
                color: {COLORS['text_muted']};
                border-radius: 4px;
                font-size: 10px; letter-spacing: 1px;
            }}
            QPushButton:hover {{
                border-color: {COLORS['accent_green']};
                color: {COLORS['accent_green']};
            }}
        """

    def _preset_style(self, active: bool) -> str:
        if active:
            return f"""
                QPushButton {{
                    background: {COLORS['accent_blue']};
                    border: 1px solid {COLORS['accent_blue']};
                    color: {COLORS['bg_primary']};
                    border-radius: 4px;
                    font-size: 10px; font-weight: bold;
                }}
            """
        return f"""
            QPushButton {{
                background: transparent;
                border: 1px solid {COLORS['border_accent']};
                color: {COLORS['text_secondary']};
                border-radius: 4px;
                font-size: 10px;
            }}
            QPushButton:disabled {{
                border-color: {COLORS['border']};
                color: {COLORS['text_muted']};
            }}
            QPushButton:hover:!disabled {{
                border-color: {COLORS['accent_blue']};
                color: {COLORS['accent_blue']};
            }}
        """

    # ── Public API ─────────────────────────────────────────────────────────
    def set_power(self, value: int):
        """Set knob position from controller (e.g. after Arduino ACK)."""
        self._knob.set_value(value, emit=False)
        self._update_watt_label(value)
        self._update_preset_highlight(value)

    def set_enabled(self, active: bool):
        """
        Sync toggle visual state from controller WITHOUT emitting relay_changed.
        FIX: Previously called _on_toggle() which emits relay_changed, causing
        an infinite loop: error → fault → emergency_off → set_enabled →
        relay_changed → send_command → error → fault → ...
        Now we update visuals only, with no signal emission.
        """
        self._enabled = active
        self._toggle_btn.blockSignals(True)
        self._toggle_btn.setChecked(active)
        self._toggle_btn.blockSignals(False)
        self._toggle_btn.setText("ON" if active else "ENABLE")
        self._toggle_btn.setStyleSheet(self._toggle_style(active))
        self._knob.setEnabled(active)
        for btn in self._preset_btns:
            btn.setEnabled(active)
        if not active:
            self._knob.set_value(0, emit=False)
            self._watt_lbl.setText("Estimated output:  -- W")
        # NOTE: relay_changed is intentionally NOT emitted here

    def get_value(self) -> int:
        return self._knob.value


# Need QPushButton in scope for PowerControl
from PySide6.QtWidgets import QPushButton