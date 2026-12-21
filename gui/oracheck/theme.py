"""화면 색·글꼴·공통 스타일. 모든 화면이 이 값만 쓴다."""

FONT = '"Malgun Gothic", "맑은 고딕", "Noto Sans KR", "Segoe UI", sans-serif'
MONO = '"Consolas", "D2Coding", "JetBrains Mono", monospace'

BG = "#F4F6F9"
SURFACE = "#FFFFFF"
BORDER = "#DDE2EA"
TEXT = "#1B2330"
MUTED = "#5B6575"
ACCENT = "#1F4BB8"
ACCENT_HOVER = "#183C95"
ACCENT_SOFT = "#E8EEFB"

# 상태: (라벨, 코드, 글자색, 배경색). 색만으로 구분하지 않도록 라벨+코드를 함께 쓰고,
# 위험/오류는 진한 배경+흰 글씨로 명도 차이도 둔다.
STATUS = {
    "CRIT": ("위험", "CRIT", "#FFFFFF", "#B42318"),
    "WARN": ("경고", "WARN", "#6B4400", "#FFE8A3"),
    "ERROR": ("오류", "ERROR", "#FFFFFF", "#4B5563"),
    "INFO": ("정보", "INFO", "#0B4FA8", "#DCEBFF"),
    "OK": ("정상", "OK", "#14632C", "#DDF5E3"),
}
STATUS_ORDER = ["CRIT", "WARN", "ERROR", "INFO", "OK"]

QSS = f"""
* {{ font-family: {FONT}; font-size: 13px; color: {TEXT}; }}
QMainWindow, #Content {{ background: {BG}; }}
#Sidebar {{ background: {SURFACE}; border-right: 1px solid {BORDER}; }}
#Brand {{ font-size: 17px; font-weight: 700; }}
#BrandSub {{ color: {MUTED}; font-size: 11px; }}
#NavButton {{
    text-align: left; padding: 10px 14px; border: none; border-radius: 8px;
    background: transparent; font-size: 14px; color: {TEXT};
}}
#NavButton:hover {{ background: #EEF1F6; }}
#NavButton:checked {{ background: {ACCENT_SOFT}; color: {ACCENT}; font-weight: 700; }}
#NavSection {{ color: {MUTED}; font-size: 11px; padding: 14px 14px 4px 14px; }}
#ReadOnlyBox {{ background: #F7F9FC; border: 1px solid {BORDER}; border-radius: 8px; }}
#ReadOnlyBox QLabel {{ color: {MUTED}; font-size: 11px; }}

#TopBar {{ background: {SURFACE}; border-bottom: 1px solid {BORDER}; }}
#PageTitle {{ font-size: 22px; font-weight: 700; }}
#PageSub {{ color: {MUTED}; font-size: 13px; }}
#Card {{ background: {SURFACE}; border: 1px solid {BORDER}; border-radius: 10px; }}
#CardTitle {{ font-size: 15px; font-weight: 700; }}
#Muted {{ color: {MUTED}; }}
#Small {{ color: {MUTED}; font-size: 11px; }}
#Mono {{ font-family: {MONO}; }}
#Sample {{ color: {MUTED}; font-size: 11px; border: 1px solid {BORDER}; border-radius: 4px; padding: 2px 6px; }}

QPushButton {{
    background: {SURFACE}; border: 1px solid #C5CCD8; border-radius: 6px;
    padding: 8px 14px; min-height: 22px;
}}
QPushButton:hover {{ background: #F1F4F9; }}
QPushButton:disabled {{ color: #9AA3B2; background: #F4F6F9; }}
QPushButton#Primary {{ background: {ACCENT}; border-color: {ACCENT}; color: white; font-weight: 700; }}
QPushButton#Primary:hover {{ background: {ACCENT_HOVER}; }}
QPushButton#Primary:disabled {{ background: #9DB0DE; border-color: #9DB0DE; }}
QPushButton#Link {{ border: none; background: transparent; color: {ACCENT}; padding: 4px; text-decoration: underline; }}
QPushButton#Seg {{ border-radius: 0; padding: 6px 14px; }}
QPushButton#Seg:checked {{ background: {ACCENT_SOFT}; color: {ACCENT}; font-weight: 700; border-color: {ACCENT}; }}

QLineEdit, QComboBox, QSpinBox {{
    background: {SURFACE}; border: 1px solid #C5CCD8; border-radius: 6px; padding: 7px 9px; min-height: 20px;
}}
QLineEdit:focus, QComboBox:focus, QSpinBox:focus {{ border: 2px solid {ACCENT}; padding: 6px 8px; }}
QSpinBox::up-button, QSpinBox::down-button {{ width: 0; border: none; }}
QComboBox QAbstractItemView {{ background: white; selection-background-color: {ACCENT_SOFT}; selection-color: {TEXT}; }}
QRadioButton, QCheckBox {{ spacing: 8px; }}

QTableWidget {{
    background: {SURFACE}; border: 1px solid {BORDER}; border-radius: 8px;
    gridline-color: transparent; selection-background-color: {ACCENT_SOFT}; selection-color: {TEXT};
}}
QTableWidget::item {{ border-bottom: 1px solid #EDF0F4; padding: 6px; }}
QHeaderView::section {{
    background: #F7F9FC; border: none; border-bottom: 1px solid {BORDER};
    padding: 8px 6px; color: {MUTED}; font-size: 12px; font-weight: 700;
}}
QPlainTextEdit#Code {{
    font-family: {MONO}; font-size: 12px; background: #F7F9FC; border: 1px solid {BORDER}; border-radius: 6px;
}}
QProgressBar {{ border: none; background: #E6EAF0; border-radius: 4px; height: 8px; text-align: center; }}
QProgressBar::chunk {{ background: {ACCENT}; border-radius: 4px; }}
QScrollArea {{ border: none; background: transparent; }}
QScrollArea > QWidget > QWidget#Content, #Content {{ background: {BG}; }}
QComboBox QAbstractItemView {{ color: {TEXT}; border: 1px solid {BORDER}; outline: 0; }}
QToolTip {{ background: {TEXT}; color: white; border: none; padding: 6px; }}
"""


def badge_style(code: str) -> str:
    _, _, fg, bg = STATUS[code]
    return (f"background:{bg}; color:{fg}; border-radius:4px; padding:3px 8px;"
            f"font-weight:700; font-size:12px;")


def apply(app):
    """Windows 다크 모드와 상관없이 항상 밝은 테마로 그린다.

    Qt 6.5+ 의 Fusion 스타일은 OS 색 구성(다크 모드)을 따라 어두운 팔레트를 쓰기 때문에,
    QSS 로 지정하지 않은 배경(스크롤 영역, 콤보 목록, 체크박스 등)이 검게 나온다.
    """
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QColor, QPalette

    try:
        app.styleHints().setColorScheme(Qt.ColorScheme.Light)
    except AttributeError:  # Qt 6.8 미만
        pass
    app.setStyle("Fusion")
    p = QPalette()
    roles = {
        QPalette.Window: BG, QPalette.WindowText: TEXT, QPalette.Base: SURFACE,
        QPalette.AlternateBase: "#F7F9FC", QPalette.ToolTipBase: TEXT, QPalette.ToolTipText: "#FFFFFF",
        QPalette.PlaceholderText: "#9AA3B2", QPalette.Text: TEXT, QPalette.Button: SURFACE,
        QPalette.ButtonText: TEXT, QPalette.BrightText: "#FFFFFF", QPalette.Light: "#FFFFFF",
        QPalette.Midlight: "#EEF1F6", QPalette.Mid: "#C5CCD8", QPalette.Dark: "#9AA3B2",
        QPalette.Shadow: "#7A8494", QPalette.Highlight: ACCENT, QPalette.HighlightedText: "#FFFFFF",
        QPalette.Link: ACCENT, QPalette.LinkVisited: ACCENT_HOVER,
    }
    for role, color in roles.items():
        p.setColor(role, QColor(color))
    for role in (QPalette.WindowText, QPalette.Text, QPalette.ButtonText):
        p.setColor(QPalette.Disabled, role, QColor("#9AA3B2"))
    app.setPalette(p)
    app.setStyleSheet(QSS)
