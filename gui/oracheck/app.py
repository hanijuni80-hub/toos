"""OraCheck 메인 창: 왼쪽 메뉴 + 상단 대상 DB 표시 + 화면 전환."""
import sys

from PySide6.QtCore import QSize, Qt
from PySide6.QtWidgets import (
    QApplication, QButtonGroup, QComboBox, QFrame, QHBoxLayout, QMainWindow, QPushButton,
    QStackedWidget, QVBoxLayout, QWidget,
)

from . import __version__, theme
from . import oraclient
from .profiles import Store
from .page_awr import AwrPage
from .page_connect import ConnectPage
from .page_daily import DailyPage
from .page_monitor import MonitorPage
from .page_planned import ash_page, sql_page
from .icons import app_icon, nav_icon
from .widgets import chip, label

NAV = [("connect", "접속 관리"), ("daily", "일일점검"), ("monitor", "실시간 모니터링"),
       ("ash", "ASH Viewer"), ("sql", "SQL Analyzer"), ("awr", "AWR 분석")]


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("OraCheck · Oracle 점검 도우미")
        self.setWindowIcon(app_icon())
        self.resize(1440, 900)
        self.store = Store()
        oraclient.SETTING = self.store.settings.get("client_mode", "auto")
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
        self.pages = {"connect": ConnectPage(self.store), "daily": DailyPage(self.store, self.current_profile),
                      "monitor": MonitorPage(),
                      "ash": ash_page(), "sql": sql_page(), "awr": AwrPage()}
        for key, _ in NAV:
            self.stack.addWidget(self.pages[key])
        self.pages["connect"].open_check.connect(self._open_check)
        self.pages["connect"].profiles_changed.connect(self._reload_targets)
        rv.addWidget(self.stack, 1)
        h.addWidget(right, 1)
        self.setCentralWidget(central)
        self.go("daily" if len(self.store.profiles) > 1 else "connect")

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
        bt.addWidget(label("OraCheck", "Brand"))
        bt.addWidget(label("Oracle 점검 도우미", "BrandSub"))
        brand.addLayout(bt)
        brand.addStretch()
        v.addLayout(brand)
        v.addSpacing(16)

        self.nav = QButtonGroup(self)
        self.nav_buttons = {}
        for key, text in NAV:
            b = QPushButton("  " + text)
            b.setIcon(nav_icon(key))
            b.setIconSize(QSize(20, 20))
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
        v.addWidget(label(f"OraCheck v{__version__}", "Small"))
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
        self.target.setMinimumWidth(200)
        self.target.setAccessibleName("대상 DB 선택")
        h.addWidget(self.target)
        h.addWidget(chip("읽기 전용", "#14632C", "#DDF5E3"))
        self.target_info = label("", "Small")
        h.addWidget(self.target_info)
        self.target.currentIndexChanged.connect(self._target_changed)
        h.addStretch()
        self.sample_tag = label("예시 데이터", "Sample")
        h.addWidget(self.sample_tag, 0, Qt.AlignVCenter)
        self._reload_targets()
        return bar

    def current_profile(self):
        return self.store.get(self.target.currentData() or "")

    def _reload_targets(self, select=None):
        cur = select or self.target.currentData() or self.store.settings.get("last_profile")
        self.target.blockSignals(True)
        self.target.clear()
        for p in self.store.profiles:
            self.target.addItem(f"{p.name} · {p.env}", p.name)
        i = self.target.findData(cur)
        self.target.setCurrentIndex(i if i >= 0 else 0)
        self.target.blockSignals(False)
        self._target_changed()

    def _target_changed(self, *_):
        p = self.current_profile()
        if not p:
            return
        self.target_info.setText(f"{p.user} @ {p.host}" + (" · TCPS" if p.protocol == "tcps" else "") + (" · SSH" if p.ssh_enabled else ""))
        self.sample_tag.setVisible(p.demo)
        if self.store.settings.get("last_profile") != p.name:
            self.store.settings["last_profile"] = p.name
            self.store.save()

    def _open_check(self, name):
        self._reload_targets(name)
        self.go("daily")

    def go(self, key):
        self.stack.setCurrentWidget(self.pages[key])
        self.nav_buttons[key].setChecked(True)


def main():
    QApplication.setHighDpiScaleFactorRoundingPolicy(Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
    app = QApplication(sys.argv)
    app.setApplicationName("OraCheck")
    app.setStyle("Fusion")
    app.setStyleSheet(theme.QSS)
    w = MainWindow()
    w.show()
    return app.exec()
