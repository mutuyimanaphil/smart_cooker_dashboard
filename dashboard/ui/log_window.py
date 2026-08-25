"""
ui/log_window.py
LogPanel — scrollable system event log.
Maps to flowchart events: Send alert, Command accepted/rejected,
Fault detected, Safety conditions, Serial connect/disconnect.
"""

from datetime import datetime
from PySide6.QtWidgets import (
    QVBoxLayout, QHBoxLayout, QPushButton, QLabel,
    QScrollArea, QWidget
)
from PySide6.QtCore import Qt, QTimer
from ui.theme import COLORS
from ui.widgets import Card, LogEntry


class LogPanel(Card):
    """
    Scrollable log panel. Call add_log(level, message) from anywhere.
    Levels: INFO | WARNING | ERROR | OK | FAULT
    Maps to flowchart: Send alert → log; any state transition → log.
    """

    MAX_ENTRIES = 200   # prevent unbounded memory growth

    def __init__(self, parent=None):
        super().__init__(parent, accent_color=COLORS["accent_cyan"])
        self._entry_count = 0
        from PySide6.QtWidgets import QSizePolicy
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self._build_ui()

    def _build_ui(self):
        outer = QVBoxLayout(self)
        outer.setContentsMargins(18, 14, 18, 14)
        outer.setSpacing(8)

        # Header row
        header = QHBoxLayout()
        title = QLabel("SYSTEM LOG")
        title.setStyleSheet(
            f"font-size: 10px; letter-spacing: 3px; "
            f"color: {COLORS['text_muted']}; font-weight: bold;"
        )
        header.addWidget(title)
        header.addStretch()

        self._count_lbl = QLabel("0 entries")
        self._count_lbl.setStyleSheet(
            f"font-size: 10px; color: {COLORS['text_muted']};"
        )
        header.addWidget(self._count_lbl)
        header.addSpacing(10)

        clear_btn = QPushButton("CLEAR")
        clear_btn.setFixedHeight(24)
        clear_btn.setStyleSheet(f"""
            QPushButton {{
                background: transparent;
                border: 1px solid {COLORS['border_accent']};
                color: {COLORS['text_muted']};
                border-radius: 4px;
                font-size: 10px; letter-spacing: 1px;
                padding: 2px 8px;
            }}
            QPushButton:hover {{
                border-color: {COLORS['accent_cyan']};
                color: {COLORS['accent_cyan']};
            }}
        """)
        clear_btn.clicked.connect(self.clear)
        header.addWidget(clear_btn)
        outer.addLayout(header)

        # Scroll area — no fixed height, expands to fill available space
        self._scroll = QScrollArea()
        self._scroll.setWidgetResizable(True)
        self._scroll.setMinimumHeight(120)   # never collapse below this
        self._scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self._scroll.setStyleSheet("background: transparent; border: none;")
        from PySide6.QtWidgets import QSizePolicy
        self._scroll.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

        self._container = QWidget()
        self._container.setStyleSheet("background: transparent;")
        self._log_layout = QVBoxLayout(self._container)
        self._log_layout.setContentsMargins(0, 0, 0, 0)
        self._log_layout.setSpacing(0)
        self._log_layout.addStretch()

        self._scroll.setWidget(self._container)
        outer.addWidget(self._scroll, 1)   # stretch=1 → takes all remaining height

    # ── Public API ─────────────────────────────────────────────────────────
    def add_log(self, level: str, message: str):
        """
        Append a timestamped log entry.
        level: INFO | WARNING | ERROR | OK | FAULT
        """
        # Prune oldest entries if over limit
        if self._entry_count >= self.MAX_ENTRIES:
            item = self._log_layout.takeAt(0)
            if item and item.widget():
                item.widget().deleteLater()
            self._entry_count -= 1

        ts = datetime.now().strftime("%H:%M:%S")
        entry = LogEntry(ts, level, message)
        # Insert before the trailing stretch
        self._log_layout.insertWidget(self._log_layout.count() - 1, entry)
        self._entry_count += 1
        self._count_lbl.setText(f"{self._entry_count} entries")

        # Auto-scroll to bottom
        QTimer.singleShot(
            50,
            lambda: self._scroll.verticalScrollBar().setValue(
                self._scroll.verticalScrollBar().maximum()
            ),
        )

    def clear(self):
        """Remove all log entries."""
        while self._log_layout.count() > 1:
            item = self._log_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self._entry_count = 0
        self._count_lbl.setText("0 entries")

    # ── Convenience helpers matching flowchart events ──────────────────────
    def log_fault(self, message: str):
        """Flowchart: Fault Detected → Send alert."""
        self.add_log("FAULT", f"⚠ {message}")

    def log_safety_reject(self, message: str):
        """Flowchart: Safety Conditions NOT OK → Reject command."""
        self.add_log("WARNING", f"Safety: {message}")

    def log_command(self, command: str, accepted: bool):
        """Flowchart: Command Accepted / Rejected."""
        if accepted:
            self.add_log("OK", f"CMD accepted: {command}")
        else:
            self.add_log("WARNING", f"CMD rejected: {command}")