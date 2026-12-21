"""AWR 분석: 다음 단계 기능 자리. 라이선스 옵트인 화면만 보여준다."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QCheckBox, QHBoxLayout, QPushButton, QScrollArea, QVBoxLayout, QWidget

from . import theme
from .widgets import card, chip, label, page_header


class AwrPage(QWidget):
    def __init__(self):
        super().__init__()
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        inner = QWidget()
        root = QVBoxLayout(inner)
        root.setContentsMargins(28, 24, 28, 28)
        root.setSpacing(16)
        scroll.setWidget(inner)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(scroll)

        head = QHBoxLayout()
        head.addWidget(page_header("AWR 분석", "지난 시간대의 성능을 되짚어 보는 기능입니다. 다음 단계에서 만듭니다."), 1)
        head.addWidget(chip("준비 중", theme.ACCENT, theme.ACCENT_SOFT), 0, Qt.AlignTop)
        root.addLayout(head)

        f, lay = card((22, 18, 22, 20), 10)
        lay.addWidget(label("먼저 확인하세요: 라이선스", "CardTitle"))
        lay.addWidget(label(
            "AWR(DBA_HIST_*)과 ASH(V$ACTIVE_SESSION_HISTORY)는 Oracle Enterprise Edition 의 "
            "<b>Diagnostics Pack</b> 라이선스가 있어야 조회할 수 있습니다. 라이선스 없이 조회하면 감사 때 문제가 될 수 있어, "
            "OraCheck 는 아래 확인란을 켠 DB 에서만 AWR 기능을 씁니다.", wrap=True))
        self.optin = QCheckBox("이 DB 는 Diagnostics Pack 라이선스를 보유하고 있습니다 (DB 마다 따로 설정)")
        self.optin.setEnabled(False)
        lay.addWidget(self.optin)
        lay.addWidget(label("일일점검과 실시간 모니터링은 이 라이선스 없이 쓸 수 있습니다.", "Small"))
        root.addWidget(f)

        f2, lay2 = card((22, 18, 22, 20), 8)
        lay2.addWidget(label("만들 예정인 기능", "CardTitle"))
        for t, d in [
            ("기간 비교", "어제 같은 시간대와 오늘의 부하·대기를 나란히 비교"),
            ("느려진 시간대 찾기", "평균 활성 세션이 튄 구간을 그래프에서 골라 원인 SQL·대기 확인"),
            ("Top SQL 이력", "특정 SQL 의 실행 계획 변화와 1회당 시간 추이"),
            ("AWR 리포트 저장", "선택 구간의 요약을 HTML 로 저장"),
        ]:
            row = QHBoxLayout()
            row.addWidget(label(f"<b>{t}</b>"), 0)
            row.addWidget(label(d, "Muted"), 1)
            lay2.addLayout(row)
        b = QPushButton("기간 선택하기")
        b.setEnabled(False)
        lay2.addWidget(b, 0, Qt.AlignLeft)
        root.addWidget(f2)
        root.addStretch()
