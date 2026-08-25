"""
ui/settings_window.py
SettingsDialog — serial port configuration popup.
Opens from the top bar. Emits settings_saved(port, baud) on confirm.
Maps to flowchart: Start → Idle/Ready (initial serial config before connection).
"""

from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QComboBox, QFrame
)
from PySide6.QtCore import Signal, Qt
from ui.theme import COLORS

# Try to import serial for port discovery; fall back gracefully if not installed
try:
    import serial.tools.list_ports
    _SERIAL_AVAILABLE = True
except ImportError:
    _SERIAL_AVAILABLE = False


class SettingsDialog(QDialog):
    """
    Modal dialog for serial port & baud rate configuration.
    On save, emits settings_saved(port: str, baud: int).
    """

    settings_saved = Signal(str, int)   # (port, baud_rate)

    BAUD_RATES = ["9600", "19200", "38400", "57600", "115200", "230400"]

    def __init__(self, current_port: str = "", current_baud: str = "115200", parent=None):
        super().__init__(parent)
        self.setWindowTitle("Connection Settings")
        self.setFixedSize(380, 280)
        self.setModal(True)
        self.setStyleSheet(f"""
            QDialog {{
                background: {COLORS['bg_secondary']};
                color: {COLORS['text_primary']};
                font-family: 'Consolas', monospace;
                border: 1px solid {COLORS['border_accent']};
                border-radius: 10px;
            }}
            QComboBox {{
                background: {COLORS['bg_card']};
                color: {COLORS['text_primary']};
                border: 1px solid {COLORS['border_accent']};
                border-radius: 5px;
                padding: 6px 10px;
                font-family: 'Consolas', monospace;
                font-size: 12px;
            }}
            QComboBox::drop-down {{ border: none; }}
            QComboBox QAbstractItemView {{
                background: {COLORS['bg_card']};
                color: {COLORS['text_primary']};
                selection-background-color: {COLORS['accent_blue']};
            }}
        """)
        self._build_ui(current_port, current_baud)

    def _build_ui(self, current_port: str, current_baud: str):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(16)

        # Title
        title = QLabel("CONNECTION SETTINGS")
        title.setStyleSheet(
            f"font-size: 11px; letter-spacing: 3px; "
            f"color: {COLORS['accent_cyan']}; font-weight: bold;"
        )
        layout.addWidget(title)

        sep = QFrame()
        sep.setFrameShape(QFrame.HLine)
        sep.setStyleSheet(f"color: {COLORS['border']};")
        layout.addWidget(sep)

        # Serial Port row
        port_row = QHBoxLayout()
        port_lbl = QLabel("Serial Port")
        port_lbl.setStyleSheet(f"font-size: 12px; color: {COLORS['text_secondary']};")
        port_lbl.setFixedWidth(110)

        self._port_combo = QComboBox()
        self._port_combo.setMinimumWidth(160)
        self._populate_ports(current_port)

        refresh_btn = QPushButton("↻")
        refresh_btn.setFixedSize(30, 30)
        refresh_btn.setToolTip("Refresh port list")
        refresh_btn.clicked.connect(lambda: self._populate_ports(self._port_combo.currentText()))

        port_row.addWidget(port_lbl)
        port_row.addWidget(self._port_combo)
        port_row.addWidget(refresh_btn)
        layout.addLayout(port_row)

        # Baud Rate row
        baud_row = QHBoxLayout()
        baud_lbl = QLabel("Baud Rate")
        baud_lbl.setStyleSheet(f"font-size: 12px; color: {COLORS['text_secondary']};")
        baud_lbl.setFixedWidth(110)

        self._baud_combo = QComboBox()
        self._baud_combo.addItems(self.BAUD_RATES)
        idx = self._baud_combo.findText(current_baud)
        if idx >= 0:
            self._baud_combo.setCurrentIndex(idx)

        baud_row.addWidget(baud_lbl)
        baud_row.addWidget(self._baud_combo)
        layout.addLayout(baud_row)

        layout.addStretch()

        # Buttons
        btn_row = QHBoxLayout()
        btn_row.addStretch()

        cancel_btn = QPushButton("CANCEL")
        cancel_btn.setFixedWidth(90)
        cancel_btn.clicked.connect(self.reject)

        save_btn = QPushButton("CONNECT")
        save_btn.setFixedWidth(100)
        save_btn.setStyleSheet(f"""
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
        save_btn.clicked.connect(self._on_save)

        btn_row.addWidget(cancel_btn)
        btn_row.addSpacing(8)
        btn_row.addWidget(save_btn)
        layout.addLayout(btn_row)

    def _populate_ports(self, current: str = ""):
        self._port_combo.clear()
        if _SERIAL_AVAILABLE:
            ports = [p.device for p in serial.tools.list_ports.comports()]
        else:
            # Fallback list for development without hardware
            ports = ["/dev/ttyUSB0", "/dev/ttyUSB1", "/dev/ttyACM0", "COM3", "COM4"]

        self._port_combo.addItems(ports if ports else ["-- no ports found --"])
        idx = self._port_combo.findText(current)
        if idx >= 0:
            self._port_combo.setCurrentIndex(idx)

    def _on_save(self):
        port = self._port_combo.currentText()
        baud = int(self._baud_combo.currentText())
        self.settings_saved.emit(port, baud)
        self.accept()