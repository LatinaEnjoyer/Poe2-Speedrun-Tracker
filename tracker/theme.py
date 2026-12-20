"""Shared presentation styles."""
from PySide6.QtGui import QFont, QFontDatabase, QColor

BG, SURFACE, ELEVATED, BORDER = '#121316', '#1B1D22', '#24272E', '#30343C'
TEXT, MUTED, GOLD, GREEN, RED = '#E8E9ED', '#8B909C', '#C8A66A', '#4ADE80', '#F87171'

STYLE = f"""
QWidget {{ background: {BG}; color: {TEXT}; }}
QFrame#sidebar, QFrame#card, QTreeWidget, QTableWidget, QLineEdit, QComboBox,
QMenu, QScrollArea {{ background: {SURFACE}; border: 1px solid {BORDER}; border-radius: 6px; }}
QFrame#card QLabel, QFrame#sidebar QLabel {{ background: transparent; }}
QLabel[muted="true"] {{ color: {MUTED}; }}
QLabel#timerWarning {{ color: #F7C56D; background: #332616; border: 1px solid #D6A348;
    border-radius: 6px; padding: 6px 9px; font-weight: 650; }}
QLabel#heading {{ font-size: 24px; font-weight: 650; }}
QLabel#section {{ font-size: 16px; font-weight: 650; }}
QFrame#deathBanner {{ background: #332616; border: 1px solid #D6A348; border-radius: 6px; }}
QFrame#deathBanner[hardcoreDeath="true"] {{ background: #3B1C22; border-color: {RED}; }}
QFrame#deathBanner QLabel {{ background: transparent; }}
QLabel#deathTitle {{ color: #F7C56D; font-size: 16px; font-weight: 700; }}
QLabel#deathTitle[hardcoreDeath="true"] {{ color: {RED}; }}
QPushButton, QToolButton {{ background: {ELEVATED}; border: 1px solid {BORDER};
    border-radius: 5px; padding: 6px 9px; }}
QPushButton:hover, QToolButton:hover, QComboBox:hover {{ border-color: {GOLD}; }}
QPushButton:disabled, QToolButton:disabled {{ color: {MUTED}; background: {SURFACE}; }}
QPushButton[active="true"], QToolButton[active="true"] {{ border-color: {GOLD}; color: {GOLD}; }}
QToolButton[done="true"] {{ color: {GREEN}; }}
QPushButton#nav {{ text-align: left; padding: 8px; }}
QPushButton#nav[active="true"] {{ background: {ELEVATED}; }}
QPushButton#primary {{ background: {GOLD}; color: {BG}; font-weight: 700; }}
QPushButton#primary:disabled {{ background: {ELEVATED}; color: {MUTED}; }}
QLineEdit, QComboBox {{ padding: 6px 8px; }}
QComboBox QAbstractItemView {{ background: {SURFACE}; selection-background-color: {ELEVATED}; }}
QHeaderView::section {{ background: {ELEVATED}; color: {TEXT}; padding: 7px;
    border: 0; border-bottom: 1px solid {BORDER}; }}
QTreeWidget::item, QTableWidget::item {{ padding: 4px; }}
QTreeWidget::item:selected, QTableWidget::item:selected, QMenu::item:selected {{
    background: {ELEVATED}; color: {GOLD}; }}
QSplitter::handle {{ background: {BG}; width: 7px; }}
QScrollBar:vertical {{ background: {SURFACE}; width: 10px; margin: 0; }}
QScrollBar::handle:vertical {{ background: {BORDER}; min-height: 22px; border-radius: 4px; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
"""


def font(*families, size=10):
    available = QFontDatabase.families()
    return QFont(next((name for name in families if name in available), families[-1]), size)


def mono(size=10):
    return font('JetBrains Mono', 'Cascadia Mono', 'Consolas', 'Courier New', size=size)


def tone(widget, color):
    palette = widget.palette()
    palette.setColor(widget.foregroundRole(), QColor(color))
    widget.setPalette(palette)
