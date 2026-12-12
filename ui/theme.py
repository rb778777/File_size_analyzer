"""F-Analyzer Theme — Gold & Black premium color palette and styling."""
from PyQt6.QtWidgets import QApplication
from PyQt6.QtGui import QFont, QFontDatabase


class Colors:
    """Application color constants — Gold & Black high-contrast palette."""
    # Backgrounds
    BG_PRIMARY = "#0A0A0A"       # Deep black
    BG_SECONDARY = "#111111"     # Slightly lighter black
    BG_CARD = "#1A1A1A"         # Card/panel background
    BG_HOVER = "#252525"        # Hover state
    BG_INPUT = "#1E1E1E"        # Input field background
    BG_OVERLAY = "rgba(0, 0, 0, 0.85)"  # Overlay backdrop
    
    # Gold accents
    GOLD_PRIMARY = "#FFD700"     # Pure gold
    GOLD_SECONDARY = "#DAA520"   # Goldenrod
    GOLD_ACCENT = "#FFC107"     # Amber
    GOLD_DARK = "#B8860B"       # Dark goldenrod
    GOLD_LIGHT = "#FFE44D"      # Light gold
    GOLD_GLOW = "rgba(255, 215, 0, 0.15)"  # Subtle gold glow
    
    # Text
    TEXT_PRIMARY = "#F5F5F5"     # Primary white text
    TEXT_SECONDARY = "#B0B0B0"   # Secondary grey text
    TEXT_MUTED = "#707070"      # Muted text
    TEXT_GOLD = "#FFD700"       # Gold text for emphasis
    
    # Borders
    BORDER = "#2A2A2A"          # Subtle border
    BORDER_LIGHT = "#333333"    # Lighter border
    BORDER_GOLD = "rgba(255, 215, 0, 0.3)"  # Gold border
    
    # Status
    ERROR = "#FF4444"
    SUCCESS = "#00C853"
    WARNING = "#FF9800"
    
    # Category colors for charts
    CATEGORY_COLORS = [
        "#FFD700",  # Gold — Large Files
        "#FF8C00",  # Dark Orange — Medium Files
        "#FF4500",  # Orange Red — Small Files
        "#DA70D6",  # Orchid — Very Small Files
        "#4169E1",  # Royal Blue — Short Files
        "#00CED1",  # Dark Turquoise — Minimum Files
    ]


class Fonts:
    """Font configuration."""
    FAMILY = "Segoe UI"
    FAMILY_MONO = "Consolas"
    
    TITLE_SIZE = 32
    HEADING_SIZE = 24
    SUBHEADING_SIZE = 18
    BODY_SIZE = 14
    SMALL_SIZE = 12
    TINY_SIZE = 10


def get_stylesheet() -> str:
    """Generate the global QSS stylesheet for the application."""
    return f"""
        /* ===== Global ===== */
        QMainWindow, QWidget {{
            background-color: {Colors.BG_PRIMARY};
            color: {Colors.TEXT_PRIMARY};
            font-family: "{Fonts.FAMILY}";
            font-size: {Fonts.BODY_SIZE}px;
        }}
        
        /* ===== Labels ===== */
        QLabel {{
            color: {Colors.TEXT_PRIMARY};
            background: transparent;
        }}
        
        /* ===== Buttons ===== */
        QPushButton {{
            background-color: {Colors.BG_CARD};
            color: {Colors.GOLD_PRIMARY};
            border: 1px solid {Colors.BORDER_LIGHT};
            border-radius: 8px;
            padding: 12px 24px;
            font-size: {Fonts.BODY_SIZE}px;
            font-weight: bold;
            min-height: 20px;
        }}
        QPushButton:hover {{
            background-color: {Colors.BG_HOVER};
            border-color: {Colors.GOLD_PRIMARY};
        }}
        QPushButton:pressed {{
            background-color: {Colors.GOLD_DARK};
            color: {Colors.BG_PRIMARY};
        }}
        QPushButton#primaryButton {{
            background-color: {Colors.GOLD_PRIMARY};
            color: {Colors.BG_PRIMARY};
            border: none;
            font-size: {Fonts.SUBHEADING_SIZE}px;
            padding: 16px 32px;
            border-radius: 12px;
        }}
        QPushButton#primaryButton:hover {{
            background-color: {Colors.GOLD_LIGHT};
        }}
        QPushButton#primaryButton:pressed {{
            background-color: {Colors.GOLD_DARK};
        }}
        
        /* ===== Line Edits ===== */
        QLineEdit {{
            background-color: {Colors.BG_INPUT};
            color: {Colors.TEXT_PRIMARY};
            border: 1px solid {Colors.BORDER_LIGHT};
            border-radius: 8px;
            padding: 10px 16px;
            font-size: {Fonts.BODY_SIZE}px;
            selection-background-color: {Colors.GOLD_DARK};
        }}
        QLineEdit:focus {{
            border-color: {Colors.GOLD_PRIMARY};
        }}
        
        /* ===== Scroll Bars ===== */
        QScrollBar:vertical {{
            background: {Colors.BG_SECONDARY};
            width: 10px;
            border-radius: 5px;
            margin: 0;
        }}
        QScrollBar::handle:vertical {{
            background: {Colors.BORDER_LIGHT};
            border-radius: 5px;
            min-height: 30px;
        }}
        QScrollBar::handle:vertical:hover {{
            background: {Colors.GOLD_DARK};
        }}
        QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
            height: 0;
        }}
        QScrollBar:horizontal {{
            background: {Colors.BG_SECONDARY};
            height: 10px;
            border-radius: 5px;
        }}
        QScrollBar::handle:horizontal {{
            background: {Colors.BORDER_LIGHT};
            border-radius: 5px;
            min-width: 30px;
        }}
        QScrollBar::handle:horizontal:hover {{
            background: {Colors.GOLD_DARK};
        }}
        QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{
            width: 0;
        }}
        
        /* ===== Table / Tree ===== */
        QTableWidget, QTreeWidget {{
            background-color: {Colors.BG_CARD};
            alternate-background-color: {Colors.BG_SECONDARY};
            border: 1px solid {Colors.BORDER};
            border-radius: 8px;
            gridline-color: {Colors.BORDER};
            selection-background-color: {Colors.GOLD_DARK};
            selection-color: {Colors.TEXT_PRIMARY};
        }}
        QHeaderView::section {{
            background-color: {Colors.BG_SECONDARY};
            color: {Colors.GOLD_PRIMARY};
            border: none;
            border-bottom: 2px solid {Colors.GOLD_DARK};
            padding: 8px 12px;
            font-weight: bold;
            font-size: {Fonts.BODY_SIZE}px;
        }}
        QTableWidget::item {{
            padding: 6px 12px;
            border-bottom: 1px solid {Colors.BORDER};
        }}
        QTableWidget::item:hover {{
            background-color: {Colors.BG_HOVER};
        }}
        
        /* ===== Tooltips ===== */
        QToolTip {{
            background-color: {Colors.BG_CARD};
            color: {Colors.TEXT_PRIMARY};
            border: 1px solid {Colors.GOLD_DARK};
            border-radius: 4px;
            padding: 6px 10px;
            font-size: {Fonts.SMALL_SIZE}px;
        }}
        
        /* ===== Frames ===== */
        QFrame#cardFrame {{
            background-color: {Colors.BG_CARD};
            border: 1px solid {Colors.BORDER};
            border-radius: 12px;
        }}
        QFrame#cardFrame:hover {{
            border-color: {Colors.GOLD_DARK};
        }}
    """


def apply_theme(app: QApplication):
    """Apply the Gold & Black theme to the entire application."""
    app.setStyleSheet(get_stylesheet())
    font = QFont(Fonts.FAMILY, Fonts.BODY_SIZE)
    app.setFont(font)
