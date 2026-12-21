"""메뉴 아이콘. 글꼴이나 이미지 파일 없이 선으로 직접 그려서 exe 하나로 끝나게 한다."""
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap

from . import theme

SIZE = 40  # 고해상도 화면에서도 선명하도록 크게 그리고 줄여 쓴다


def _draw(kind: str, p: QPainter):
    if kind == "connect":  # 데이터베이스(원통) + 플러그
        p.drawEllipse(QRectF(6, 5, 22, 8))
        p.drawLine(QPointF(6, 9), QPointF(6, 27))
        p.drawLine(QPointF(28, 9), QPointF(28, 18))
        path = QPainterPath(QPointF(6, 27))
        path.cubicTo(QPointF(6, 32), QPointF(22, 33), QPointF(24, 31))
        p.drawPath(path)
        mid = QPainterPath(QPointF(6, 18))
        mid.cubicTo(QPointF(6, 23), QPointF(28, 23), QPointF(28, 18))
        p.drawPath(mid)
        p.drawEllipse(QPointF(30.5, 29.5), 5, 5)
        p.drawLine(QPointF(28.5, 29.5), QPointF(32.5, 29.5))
        p.drawLine(QPointF(30.5, 27.5), QPointF(30.5, 31.5))
    elif kind == "daily":  # 클립보드 + 체크
        p.drawRoundedRect(QRectF(8, 7, 24, 28), 3, 3)
        p.drawRoundedRect(QRectF(14, 4, 12, 6), 2, 2)
        path = QPainterPath(QPointF(13, 22))
        path.lineTo(QPointF(18, 27))
        path.lineTo(QPointF(27, 17))
        p.drawPath(path)
    elif kind == "monitor":  # 모니터 + 심박선
        p.drawRoundedRect(QRectF(4, 7, 32, 22), 3, 3)
        p.drawLine(QPointF(14, 34), QPointF(26, 34))
        p.drawLine(QPointF(20, 29), QPointF(20, 34))
        path = QPainterPath(QPointF(8, 19))
        for x, y in [(13, 19), (16, 13), (20, 25), (23, 16), (26, 19), (32, 19)]:
            path.lineTo(QPointF(x, y))
        p.drawPath(path)
    elif kind == "ash":  # 쌓인 막대 그래프 (시간대별 활성 세션)
        p.drawLine(QPointF(5, 34), QPointF(35, 34))
        for x, top, mid in [(9, 22, 28), (17, 12, 22), (25, 17, 26), (33, 25, 30)]:
            p.drawRoundedRect(QRectF(x - 2.5, top, 5, 34 - top - 2), 1.5, 1.5)
            p.drawLine(QPointF(x - 2.5, mid), QPointF(x + 2.5, mid))
    elif kind == "sql":  # 문서 줄 + 돋보기
        p.drawLine(QPointF(5, 9), QPointF(25, 9))
        p.drawLine(QPointF(5, 16), QPointF(19, 16))
        p.drawLine(QPointF(5, 23), QPointF(13, 23))
        p.drawEllipse(QPointF(24, 24), 7.5, 7.5)
        p.drawLine(QPointF(29.5, 29.5), QPointF(35, 35))
    elif kind == "awr":  # 시계 + 되감기 화살표 (지난 기록 분석)
        path = QPainterPath()
        path.arcMoveTo(QRectF(5, 5, 30, 30), 200)
        path.arcTo(QRectF(5, 5, 30, 30), 200, -330)
        p.drawPath(path)
        p.drawLine(QPointF(6.5, 25), QPointF(6, 18.5))
        p.drawLine(QPointF(6.5, 25), QPointF(12, 22))
        p.drawLine(QPointF(20, 12), QPointF(20, 20))
        p.drawLine(QPointF(20, 20), QPointF(26, 23))


def _pixmap(kind: str, color: str) -> QPixmap:
    pm = QPixmap(SIZE, SIZE)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    pen = QPen(QColor(color), 2.6)
    pen.setCapStyle(Qt.RoundCap)
    pen.setJoinStyle(Qt.RoundJoin)
    p.setPen(pen)
    p.setBrush(Qt.NoBrush)
    _draw(kind, p)
    p.end()
    return pm


def nav_icon(kind: str) -> QIcon:
    """선택 안 됨은 회색, 선택됨(On)은 강조색."""
    icon = QIcon()
    icon.addPixmap(_pixmap(kind, theme.MUTED), QIcon.Normal, QIcon.Off)
    icon.addPixmap(_pixmap(kind, theme.ACCENT), QIcon.Normal, QIcon.On)
    icon.addPixmap(_pixmap(kind, theme.ACCENT), QIcon.Active, QIcon.On)
    return icon


def app_icon() -> QIcon:
    """앱 아이콘: 파란 둥근 사각형 안의 흰 체크."""
    icon = QIcon()
    for s in (16, 24, 32, 48, 64, 128, 256):
        pm = QPixmap(s, s)
        pm.fill(Qt.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(theme.ACCENT))
        k = s / 64
        p.drawRoundedRect(QRectF(4 * k, 4 * k, 56 * k, 56 * k), 14 * k, 14 * k)
        pen = QPen(QColor("white"), 7 * k)
        pen.setCapStyle(Qt.RoundCap)
        pen.setJoinStyle(Qt.RoundJoin)
        p.setPen(pen)
        path = QPainterPath(QPointF(19 * k, 33 * k))
        path.lineTo(QPointF(28 * k, 42 * k))
        path.lineTo(QPointF(45 * k, 23 * k))
        p.drawPath(path)
        p.end()
        icon.addPixmap(pm)
    return icon
