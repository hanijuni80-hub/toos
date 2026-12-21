"""oratool 메인 창: 왼쪽 메뉴 + 상단 대상 DB 표시 + 화면 전환."""
import sys

from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon, QPixmap, QPainter, QColor, QFont
from PySide6.QtWidgets import (
    QApplication, QButtonGroup, QComboBox, QFrame, QHBoxLayout, QMainWindow, QPushButton,
    QStackedWidget, QVBoxLayout, QWidget,
)

from . import __version__, sample_data as sd, theme
from .page_awr import AwrPage
from .page_connect import ConnectPage
from .page_daily import DailyPage
from .page_monitor import MonitorPage
from .widgets import chip, label

NAV = [("connect", "접속 관리", "⚙"), ("daily", "일일점검", "✓"), ("monitor", "실시간 모니터링", "∿"), ("awr", "AWR 분석", "◷")]


def app_icon() -> QIcon:
    pm = QPixmap(64, 64)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.setBrush(QColor(theme.ACCENT))
    p.setPen(Qt.NoPen)
    p.drawRoundedRect(4, 4, 56, 56, 14, 14)
    p.setPen(QColor("white"))
    f = QFont("Segoe UI", 26, QFont.Bold)
    p.setFont(f)
    p.drawText(pm.rect(), Qt.AlignCenter, "o")
    p.end()
    return QIcon(pm)


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("oratool · Oracle 점검 도우미")
        self.setWindowIcon(app_icon())
        self.resize(1440, 900)
        self.setMinimumSize(1100, 700)

        central = QWidget()
        h = QHBoxLayout(central)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(0)
        h.addWidget(self._sidebar())

        right = QWidget()
        right.setObjectName("Content")
        rv = QVBoxLayout(right)
        rv.setContentsMargins(0, 0, 0, 0)
        rv.setSpacing(0)
        rv.addWidget(self._topbar())
        self.stack = QStackedWidget()
        self.pages = {"connect": ConnectPage(), "daily": DailyPage(), "monitor": MonitorPage(), "awr": AwrPage()}
        for key, _, _ in NAV:
            self.stack.addWidget(self.pages[key])
        self.pages["connect"].open_check.connect(lambda _n: self.go("daily"))
        rv.addWidget(self.stack, 1)
        h.addWidget(right, 1)
        self.setCentralWidget(central)
        self.go("connect")

    def _sidebar(self):
        side = QFrame()
        side.setObjectName("Sidebar")
        side.setFixedWidth(232)
        v = QVBoxLayout(side)
        v.setContentsMargins(14, 18, 14, 16)
        v.setSpacing(4)
        brand = QHBoxLayout()
        logo = label("")
        logo.setPixmap(app_icon().pixmap(34, 34))
        brand.addWidget(logo)
        bt = QVBoxLayout()
        bt.setSpacing(0)
        bt.addWidget(label("oratool", "Brand"))
        bt.addWidget(label("Oracle 점검 도우미", "BrandSub"))
        brand.addLayout(bt)
        brand.addStretch()
        v.addLayout(brand)
        v.addSpacing(16)

        self.nav = QButtonGroup(self)
        self.nav_buttons = {}
        for key, text, icon in NAV:
            b = QPushButton(text)
            b.setObjectName("NavButton")
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            b.setMinimumHeight(44)
            b.clicked.connect(lambda _=False, k=key: self.go(k))
            self.nav.addButton(b)
            self.nav_buttons[key] = b
            v.addWidget(b)
        v.addStretch()

        ro = QFrame()
        ro.setObjectName("ReadOnlyBox")
        rl = QVBoxLayout(ro)
        rl.setContentsMargins(12, 10, 12, 10)
        rl.setSpacing(4)
        t = label("읽기 전용 도구")
        t.setStyleSheet(f"font-weight:700; color:{theme.TEXT}; font-size:12px;")
        rl.addWidget(t)
        rl.addWidget(label("점검·모니터링은 조회(SELECT)만 합니다. DB 를 바꾸는 명령은 점검 계정 만들기에서만, 확인을 받은 뒤 실행합니다.", wrap=True))
        rl.addWidget(label("패스워드는 Windows 자격 증명 관리자에 암호화되어 보관됩니다.", wrap=True))
        v.addWidget(ro)
        v.addSpacing(6)
        v.addWidget(label(f"oratool v{__version__} · 외관 시안", "Small"))
        return side

    def _topbar(self):
        bar = QFrame()
        bar.setObjectName("TopBar")
        bar.setFixedHeight(60)
        h = QHBoxLayout(bar)
        h.setContentsMargins(28, 0, 28, 0)
        h.setSpacing(10)
        h.addWidget(label("대상 DB", "Muted"))
        self.target = QComboBox()
        for p in sd.PROFILES:
            self.target.addItem(f"{p['name']} · {p['env']}")
        self.target.setMinimumWidth(180)
        self.target.setAccessibleName("대상 DB 선택")
        h.addWidget(self.target)
        h.addWidget(chip("읽기 전용", "#14632C", "#DDF5E3"))
        h.addWidget(label("TCPS 암호화 연결 · ORAMON", "Small"))
        h.addStretch()
        h.addWidget(label("마지막 점검 2026-12-21 08:30", "Muted"))
        s = label("예시 데이터", "Sample")
        h.addWidget(s, 0, Qt.AlignVCenter)
        return bar

    def go(self, key):
        self.stack.setCurrentWidget(self.pages[key])
        self.nav_buttons[key].setChecked(True)


def main():
    QApplication.setHighDpiScaleFactorRoundingPolicy(Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
    app = QApplication(sys.argv)
    app.setApplicationName("oratool")
    app.setStyle("Fusion")
    app.setStyleSheet(theme.QSS)
    w = MainWindow()
    w.show()
    return app.exec()
