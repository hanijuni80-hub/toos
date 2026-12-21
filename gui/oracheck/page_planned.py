"""앞으로 만들 기능의 '준비 중' 안내 화면 (ASH Viewer, SQL Analyzer)."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QGridLayout, QHBoxLayout, QScrollArea, QVBoxLayout, QWidget

from . import theme
from .widgets import card, chip, label, page_header


class PlannedPage(QWidget):
    def __init__(self, title: str, intro: list[str], features: list[tuple[str, str]], notes: list[str]):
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
        head.addWidget(page_header(title, "다음 단계에서 만들 기능입니다. 지금은 소개만 볼 수 있습니다."), 1)
        head.addWidget(chip("준비 중", theme.ACCENT, theme.ACCENT_SOFT), 0, Qt.AlignTop)
        root.addLayout(head)

        f, lay = card((22, 18, 22, 20), 10)
        lay.addWidget(label("어떤 기능인가요", "CardTitle"))
        for para in intro:
            lay.addWidget(label(para, wrap=True))
        root.addWidget(f)

        f2, lay2 = card((22, 18, 22, 20), 12)
        lay2.addWidget(label("주요 기능", "CardTitle"))
        grid = QGridLayout()
        grid.setHorizontalSpacing(16)
        grid.setVerticalSpacing(12)
        for i, (t, d) in enumerate(features):
            box, bl = card((14, 12, 14, 12), 4)
            bl.addWidget(label(f"<b>{t}</b>"))
            bl.addWidget(label(d, "Muted", wrap=True))
            grid.addWidget(box, i // 2, i % 2)
        lay2.addLayout(grid)
        root.addWidget(f2)

        if notes:
            f3, lay3 = card((22, 16, 22, 18), 6)
            lay3.addWidget(label("미리 알아 둘 점", "CardTitle"))
            for n in notes:
                lay3.addWidget(label("• " + n, "Muted", wrap=True))
            root.addWidget(f3)
        root.addStretch()


def ash_page() -> PlannedPage:
    return PlannedPage(
        "ASH Viewer",
        ["Instance Monitor 와 Active Session History(ASH) 기반의 실시간 모니터링으로 DB 상태와 세션 활동을 직관적으로 분석합니다.",
         "SQL · Wait Event · Session Activity 지표를 시각화해 성능 이상징후를 빠르게 파악하고, RAC 환경에서는 Instance 별로 모니터링합니다.",
         "AWR Snapshot, ASH/AWR Report, Alert Log Viewer 로 성능 진단과 장애 원인 분석을 효율적으로 수행합니다."],
        [("Instance Monitor", "DB 상태와 주요 지표를 실시간으로 표시"),
         ("Active Session History", "시간대별 활성 세션을 SQL · Wait Event · Session 으로 나눠 그래프로 표시"),
         ("RAC Instance 별 모니터링", "노드마다 부하와 대기를 나란히 비교"),
         ("AWR Snapshot", "스냅샷 목록 확인과 구간 선택"),
         ("ASH / AWR Report", "선택한 구간의 리포트를 만들어 저장"),
         ("Alert Log Viewer", "경고 로그를 시간순으로 보고 ORA- 오류를 걸러 보기")],
        ["ASH 와 AWR(DBA_HIST_*, V$ACTIVE_SESSION_HISTORY)은 Oracle Enterprise Edition 의 Diagnostics Pack 라이선스가 있어야 씁니다. "
         "DB 마다 라이선스 보유를 확인받은 뒤에만 켭니다.",
         "점검 계정에 해당 뷰의 조회 권한을 추가로 줘야 합니다."])


def sql_page() -> PlannedPage:
    return PlannedPage(
        "SQL Analyzer",
        ["SQL Execution History 와 주요 성능 지표의 변화 이력을 분석해 성능 흐름과 이상징후를 직관적으로 파악합니다.",
         "TOP SQL_ID 추적과 그래프 기반 시각화로 성능 저하 원인을 빠르게 확인하고, SQL 별 AWR Report 추출을 지원합니다.",
         "SPM 및 SQL Profile 을 활용한 긴급 튜닝 기능으로 운영 환경의 성능 안정성과 대응 효율을 높입니다."],
        [("SQL Execution History", "SQL 별 실행 횟수 · 시간 · 읽기량의 변화 이력"),
         ("성능 지표 변화 그래프", "1회당 경과 시간, 실행 계획 변경 시점을 그래프로 표시"),
         ("TOP SQL_ID 추적", "자원을 많이 쓰는 SQL 을 골라 계속 지켜보기"),
         ("SQL 별 AWR Report", "특정 SQL_ID 의 AWR SQL 리포트 추출"),
         ("SPM 긴급 튜닝", "좋았던 실행 계획을 SQL Plan Baseline 으로 고정"),
         ("SQL Profile 긴급 튜닝", "SQL Profile 적용으로 실행 계획 보정")],
        ["SQL 별 AWR 이력과 리포트는 Diagnostics Pack, SQL Profile 은 Tuning Pack 라이선스가 필요합니다.",
         "SPM · SQL Profile 적용은 DB 설정을 바꾸는 작업입니다. 다른 화면과 달리 읽기 전용이 아니므로, "
         "적용 전에 바뀔 내용을 보여주고 확인을 받으며 되돌리기 방법을 함께 제공합니다."])
