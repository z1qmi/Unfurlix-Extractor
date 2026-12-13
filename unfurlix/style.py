from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QColor, QFont, QIcon, QPainter, QPalette, QPixmap
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QLabel, QPushButton

MARK = b"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 40 40">
<path d="M8 2h19l9 9v22a5 5 0 0 1-5 5H9a5 5 0 0 1-5-5V7a5 5 0 0 1 4-5" fill="#48dbbd"/>
<path d="M10 2v7h4V2m3 0v7h4V2m3 0v7h3V2" fill="#107565"/>
<path d="M20 14v13m-6-6 6 6 6-6m-14 11h16" stroke="#092d2a" stroke-width="3" fill="none" stroke-linejoin="round" stroke-linecap="round"/></svg>"""

GLYPHS = dict(
    settings=0xE713,
    dark=0xE708,
    light=0xE706,
    folder=0xE8B7,
    add=0xE710,
    remove=0xE738,
    start=0xE768,
    cancel=0xE71A,
    clock=0xE823,
    files=0xE8B6,
    log=0xE9D5,
    back=0xE72B,
    clear=0xE74D,
    copy=0xE8C8,
    open=0xE838,
    download=0xE896,
    check=0xE73E,
)


def mark(size):
    pix = QPixmap(size, size)
    pix.fill(Qt.transparent)
    painter = QPainter(pix)
    QSvgRenderer(MARK).render(painter)
    painter.end()
    return pix


def symbol(key, color, size=18):
    pix = QPixmap(size * 2, size * 2)
    pix.fill(Qt.transparent)
    painter = QPainter(pix)
    shapes = {
        "folder": "M2.5 6a2 2 0 0 1 2-2H10l2 3h7.5a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2h-15a2 2 0 0 1-2-2Z M3 10h18",
        "files": "M5 3h10l4 4v14H5Z M9 3v5 M13 3v5 M9 16h6",
        "log": "M2 4h20v16H2Z M6 9l3 3-3 3 M12 15h5",
    }
    if key in shapes:
        svg = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><path stroke="{color}" stroke-width="1.8" stroke-linejoin="round" stroke-linecap="round" fill="none" d="{shapes[key]}"/></svg>'
        QSvgRenderer(svg.encode()).render(painter)
        painter.end()
        pix.setDevicePixelRatio(2)
        return pix
    font = QFont("Segoe MDL2 Assets")
    font.setPixelSize((size - 2) * 2)
    painter.setFont(font)
    painter.setPen(QColor(color))
    painter.drawText(pix.rect(), Qt.AlignCenter, chr(GLYPHS[key]))
    painter.end()
    pix.setDevicePixelRatio(2)
    return pix


def apply_theme(window, dark):
    if dark:
        bg, panel, field, edge, line = "#111418", "#1b2026", "#12161b", "#3c4650", "#303740"
        fg, soft, accent, ink, hover = "#f1f5f9", "#a2b0bf", "#54dec1", "#062f29", "#2b343e"
    else:
        bg, panel, field, edge, line = "#f2f5f7", "#ffffff", "#f9fbfc", "#bac6ce", "#d6dfe5"
        fg, soft, accent, ink, hover = "#15212c", "#526372", "#007565", "#ffffff", "#e5edf0"
    pal = window.palette()
    for role, value in [
        (QPalette.Window, bg),
        (QPalette.Base, field),
        (QPalette.Text, fg),
        (QPalette.WindowText, fg),
        (QPalette.PlaceholderText, soft),
        (QPalette.Highlight, accent),
        (QPalette.HighlightedText, ink),
        (QPalette.ButtonText, fg),
        (QPalette.Button, panel),
    ]:
        pal.setColor(role, QColor(value))
    window.setPalette(pal)
    window.setStyleSheet(f"""
    QWidget {{color:{fg}; font:14px "Segoe UI";}}
    QWidget#body, QScrollArea, QWidget#page {{ background:{bg}; border:none; }}
    QFrame#panel {{background:{panel}; border:1px solid {line}; border-radius:12px}}
    QLabel {{background:transparent}}
    QLabel#brand {{font-size:22px; font-weight:700}}
    QLabel#heading {{font-size:18px; font-weight:600}}
    QLabel#label, QCheckBox {{font-weight:600}}
    QLabel#hint {{color:{soft};font-size:13px}}
    QLabel#time {{font:14px "Consolas"; color:{soft}}}
    QLabel#status {{font-weight:600; color:{accent}}}
    QFrame#rule {{background:{line};max-height:1px;min-height:1px}}
    QPushButton {{background:{panel};border:1px solid {edge};border-radius:6px;
                  padding:0 12px;min-height:34px;font-weight:600}}
    QPushButton#small {{padding:0 8px;min-height:28px;font-size:13px}}
    QPushButton#flat {{background:transparent;border-color:transparent;color:{soft};padding:0 6px}}
    QPushButton:hover {{background:{hover};border-color:{soft}}}
    QPushButton#flat:hover {{background:{hover}; color:{fg}}}
    QPushButton:pressed {{background:{edge}}}
    QPushButton:disabled {{background:transparent;color:{soft};border-color:{line};font-weight:400}}
    QPushButton#primary {{background:{accent};color:{ink};border:2px solid {accent};
                          font-weight:700;min-height:39px;padding:0 20px}}
    QPushButton#primary:hover {{background:{"#7eead2" if dark else "#005e50"}}}
    QPushButton#primary:pressed {{background:{"#32bfa3" if dark else "#004839"}}}
    QPushButton#primary:disabled {{background:{edge};border-color:{edge};color:{panel}}}
    QLineEdit,QListWidget,QPlainTextEdit {{background:{field};border:1px solid {edge}; border-radius:6px; padding:0 10px}}
    QLineEdit {{min-height:34px;placeholder-text-color:{soft}}}
    QListWidget {{padding:4px}}
    QListWidget::item {{padding:4px}}
    QListWidget::item:selected {{background:{accent};color:{ink};border-radius:3px}}
    QPlainTextEdit {{font:13px "Consolas";padding:8px;border-color:{line}}}
    QLineEdit:focus,QListWidget:focus,QPlainTextEdit:focus,QPushButton:focus,QPushButton#flat:focus,
    QCheckBox:focus {{border:1px solid {accent}}}
    QPushButton#primary:focus {{border:2px solid {fg}}}
    QCheckBox {{spacing:10px; padding:2px 0;border:1px solid transparent}}
    QCheckBox::indicator {{width:17px;height:17px;border:1px solid {soft};border-radius:4px;background:{field}}}
    QCheckBox::indicator:checked {{background:{accent};border-color:{accent}}}
    QCheckBox::indicator:hover {{border-color:{fg}}}
    QProgressBar {{border:none;background:{edge};border-radius:3px;min-height:6px;max-height:6px}}
    QProgressBar::chunk {{background:{accent};border-radius:3px}}
    QScrollBar:vertical {{background:transparent;width:12px}}
    QScrollBar::handle:vertical {{background:{edge};min-height:24px;border-radius:4px;margin:2px}}
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{height:0}}
    """)
    for b in window.findChildren(QPushButton):
        if key := b.property("symbol"):
            b.setIcon(QIcon(symbol(key, ink if b.objectName() == "primary" else fg)))
            b.setIconSize(QSize(18, 18))
    for label in window.findChildren(QLabel):
        if key := label.property("symbol"):
            label.setPixmap(symbol(key, soft, 20))
    window.checkmark = symbol("check", ink, 16)
