"""
ui/theme.py
Shared color palette and stylesheet for the Smart Cooker Dashboard.
Import COLORS and STYLESHEET into any UI module.
"""

COLORS = {
    "bg_primary":     "#17191F",
    "bg_secondary":   "#18191F",
    "bg_card":        "#1C2030",
    "bg_card_hover":  "#222840",
    "accent_blue":    "#4A9EFF",
    "accent_cyan":    "#00E5CC",
    "accent_orange":  "#FF6B35",
    "accent_green":   "#00D26A",
    "accent_red":     "#FF4560",
    "accent_yellow":  "#FFD166",
    "text_primary":   "#E8EAED",
    "text_secondary": "#8B92A5",
    "text_muted":     "#4A5168",
    "border":         "#252A3A",
    "border_accent":  "#2E3650",
}

STYLESHEET = f"""
QMainWindow, QWidget {{
    background-color: {COLORS['bg_primary']};
    color: {COLORS['text_primary']};
    font-family: 'Consolas', 'Courier New', monospace;
}}
QLabel {{
    background: transparent;
    color: {COLORS['text_primary']};
}}
QScrollArea {{
    border: none;
    background: transparent;
}}
QScrollBar:vertical {{
    background: {COLORS['bg_secondary']};
    width: 6px;
    border-radius: 3px;
}}
QScrollBar::handle:vertical {{
    background: {COLORS['border_accent']};
    border-radius: 3px;
    min-height: 30px;
}}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
    height: 0px;
}}
QPushButton {{
    border: 1px solid {COLORS['border_accent']};
    border-radius: 6px;
    padding: 8px 18px;
    background: {COLORS['bg_card']};
    color: {COLORS['text_primary']};
    font-family: 'Consolas', monospace;
    font-size: 12px;
    letter-spacing: 1px;
}}
QPushButton:hover {{
    background: {COLORS['bg_card_hover']};
    border-color: {COLORS['accent_blue']};
    color: {COLORS['accent_blue']};
}}
QPushButton:pressed {{
    background: {COLORS['accent_blue']};
    color: {COLORS['bg_primary']};
}}
QProgressBar {{
    border: none;
    border-radius: 3px;
    background: {COLORS['bg_secondary']};
    height: 6px;
}}
QProgressBar::chunk {{
    border-radius: 3px;
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
        stop:0 {COLORS['accent_cyan']}, stop:1 {COLORS['accent_blue']});
}}
"""