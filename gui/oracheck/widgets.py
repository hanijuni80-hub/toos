"""여러 화면이 같이 쓰는 작은 부품."""
from PySide6.QtCore import Qt, QPointF
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QSizePolicy, QVBoxLayout, QWidget

from . import theme


def label(text: str, obj: str = "", wrap: bool = False) -> QLabel:
    w = QLabel(text)
    if obj:
        w.setObjectName(obj)
    w.setWordWrap(wrap)
    w.setTextInteractionFlags(Qt.TextSelectableByMouse)
    return w


def card(margins=(18, 16, 18, 16), spacing=10) -> tuple[QFrame, QVBoxLayout]:
    f = QFrame()
    f.setObjectName("Card")
    lay = QVBoxLayout(f)
    lay.setContentsMargins(*margins)
    lay.setSpacing(spacing)
    return f, lay


def badge(code: str) -> QLabel:
    name, c, _, _ = theme.STATUS[code]
    b = QLabel(f"{name} {c}")
    b.setStyleSheet(theme.badge_style(code))
    b.setAlignment(Qt.AlignCenter)
    b.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
    return b


def badge_cell(code: str) -> QWidget:
    """표 셀 안에 배지를 왼쪽 정렬로 넣는다."""
    w = QWidget()
    lay = QHBoxLayout(w)
    lay.setContentsMargins(8, 0, 8, 0)
    lay.addWidget(badge(code))
    lay.addStretch()
    return w


def chip(text: str, fg: str, bg: str) -> QLabel:
    c = QLabel(text)
    c.setStyleSheet(f"background:{bg}; color:{fg}; border-radius:4px; padding:2px 7px; font-size:11px; font-weight:700;")
    c.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
    return c


def page_header(title: str, sub: str) -> QWidget:
    w = QWidget()
    lay = QVBoxLayout(w)
    lay.setContentsMargins(0, 0, 0, 0)
    lay.setSpacing(4)
    lay.addWidget(label(title, "PageTitle"))
    lay.addWidget(label(sub, "PageSub", wrap=True))
    return w


class Sparkline(QWidget):
    """최근 값 추이를 그리는 작은 선 그래프."""

    def __init__(self, values=None, color=theme.ACCENT, parent=None):
        super().__init__(parent)
        self.values = list(values or [])
        self.color = QColor(color)
        self.setMinimumHeight(38)
        self.setAccessibleName("최근 추이 그래프")

    def set_values(self, values):
        self.values = list(values)
        self.update()

    def paintEvent(self, _):
        if len(self.values) < 2:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height() - 4
        lo, hi = min(self.values), max(self.values)
        span = (hi - lo) or 1
        step = w / (len(self.values) - 1)
        pts = [QPointF(i * step, 2 + h - (v - lo) / span * (h - 4)) for i, v in enumerate(self.values)]
        area = QPainterPath(QPointF(0, h + 2))
        for pt in pts:
            area.lineTo(pt)
        area.lineTo(QPointF(w, h + 2))
        fill = QColor(self.color)
        fill.setAlpha(28)
        p.fillPath(area, fill)
        line = QPainterPath(pts[0])
        for pt in pts[1:]:
            line.lineTo(pt)
        p.setPen(QPen(self.color, 1.8))
        p.drawPath(line)


class HBar(QWidget):
    """값 비율 막대 (대기 이벤트 등)."""

    def __init__(self, ratio: float, color: str, parent=None):
        super().__init__(parent)
        self.ratio, self.color = ratio, QColor(color)
        self.setFixedHeight(8)

    def set_ratio(self, r):
        self.ratio = r
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#E6EAF0"))
        p.drawRoundedRect(self.rect(), 4, 4)
        r = self.rect()
        r.setWidth(int(r.width() * max(0.0, min(1.0, self.ratio))))
        p.setBrush(self.color)
        p.drawRoundedRect(r, 4, 4)


WAIT_CLASS_COLOR = {
    "CPU": "#2E7D5B", "User I/O": "#1F4BB8", "Application": "#B42318",
    "Commit": "#8A6100", "Concurrency": "#7A3FB0", "System I/O": "#0E7490",
}
