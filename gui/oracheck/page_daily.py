"""일일점검 결과 화면."""
from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QAbstractItemView, QFileDialog, QFrame, QHBoxLayout, QHeaderView, QMessageBox, QPlainTextEdit,
    QProgressBar, QPushButton, QScrollArea, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)

from . import sample_data as sd, theme
from .widgets import badge, badge_cell, card, label, page_header


class DailyPage(QWidget):
    def __init__(self):
        super().__init__()
        self.checks = sorted(sd.CHECKS, key=lambda c: theme.STATUS_ORDER.index(c[2]))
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
        head.addWidget(page_header("일일점검 결과",
                                   "매일 확인해야 할 12개 항목을 한 번에 점검합니다. 위험·경고 항목부터 보세요."), 1)
        self.run_btn = QPushButton("⟳  지금 점검")
        self.run_btn.setObjectName("Primary")
        self.run_btn.setMinimumHeight(40)
        self.run_btn.clicked.connect(self.run_check)
        head.addWidget(self.run_btn, 0, Qt.AlignTop)
        root.addLayout(head)

        self.progress_box = QFrame()
        pl = QVBoxLayout(self.progress_box)
        pl.setContentsMargins(0, 0, 0, 0)
        self.progress_text = label("", "Muted")
        self.progress = QProgressBar()
        self.progress.setRange(0, len(self.checks))
        self.progress.setTextVisible(False)
        self.progress.setFixedHeight(8)
        pl.addWidget(self.progress_text)
        pl.addWidget(self.progress)
        self.progress_box.hide()
        root.addWidget(self.progress_box)

        root.addWidget(self._verdict())
        root.addLayout(self._counts())

        body = QHBoxLayout()
        body.setSpacing(16)
        body.addWidget(self._table(), 3)
        body.addWidget(self._detail(), 2)
        root.addLayout(body)
        root.addWidget(label("종료 코드 2 (위험) · 작업 스케줄러로 매일 자동 점검하면 같은 결과를 HTML 리포트로 남깁니다.", "Small"))
        self.table.selectRow(0)

    def _verdict(self):
        f, lay = card((22, 18, 22, 18), 6)
        cnt = {k: sum(1 for c in self.checks if c[2] == k) for k in theme.STATUS}
        row = QHBoxLayout()
        icon = label("!")
        icon.setFixedSize(44, 44)
        icon.setAlignment(Qt.AlignCenter)
        icon.setStyleSheet("background:#B42318; color:white; border-radius:22px; font-size:24px; font-weight:800;")
        row.addWidget(icon)
        txt = QVBoxLayout()
        txt.setSpacing(2)
        txt.addWidget(label("전체 판정: 위험 (CRIT)", "Small"))
        t = label(f"조치 필요 — 위험 {cnt['CRIT']}건, 경고 {cnt['WARN']}건")
        t.setStyleSheet("font-size:24px; font-weight:800;")
        txt.addWidget(t)
        txt.addWidget(label("테이블스페이스 USERS 가 거의 찼습니다. 오늘 안에 공간 확보가 필요합니다.", "Muted"))
        row.addLayout(txt, 1)
        meta = QVBoxLayout()
        meta.setSpacing(2)
        for k, v in [("DB", "PRODDB · PRIMARY · READ WRITE"), ("점검 시각", "2026-12-21 08:30"), ("점검 항목", "12개 · 총 3.3초")]:
            meta.addWidget(label(f"<span style='color:{theme.MUTED}'>{k}</span>&nbsp;&nbsp;<b>{v}</b>"))
        row.addLayout(meta)
        lay.addLayout(row)
        return f

    def _counts(self):
        row = QHBoxLayout()
        row.setSpacing(12)
        desc = {"CRIT": "바로 조치", "WARN": "오늘 중 확인", "ERROR": "점검 자체 실패", "INFO": "참고용", "OK": "문제 없음"}
        for k in theme.STATUS_ORDER:
            f, lay = card((16, 12, 16, 12), 4)
            lay.addWidget(badge(k), 0, Qt.AlignLeft)
            n = label(str(sum(1 for c in self.checks if c[2] == k)))
            n.setStyleSheet("font-size:28px; font-weight:800;")
            lay.addWidget(n)
            lay.addWidget(label(desc[k], "Small"))
            row.addWidget(f, 1)
        return row

    def _table(self):
        f, lay = card((0, 14, 0, 0), 10)
        top = QHBoxLayout()
        top.setContentsMargins(18, 0, 18, 0)
        top.addWidget(label("점검 항목 12개", "CardTitle"))
        top.addWidget(label("위험·경고 먼저 · 행을 누르면 오른쪽에 설명이 나옵니다", "Small"))
        top.addStretch()
        html = QPushButton("HTML 리포트 저장")
        html.clicked.connect(lambda: self._export("HTML 리포트", "OraCheck_PRODDB_20261221.html"))
        js = QPushButton("JSON 내보내기")
        js.clicked.connect(lambda: self._export("JSON", "OraCheck_PRODDB_20261221.json"))
        top.addWidget(html)
        top.addWidget(js)
        lay.addLayout(top)

        t = QTableWidget(len(self.checks), 4)
        self.table = t
        t.setHorizontalHeaderLabels(["상태", "점검 항목", "결과 · 다음에 할 일", "소요"])
        t.verticalHeader().hide()
        t.setShowGrid(False)
        t.setSelectionBehavior(QAbstractItemView.SelectRows)
        t.setSelectionMode(QAbstractItemView.SingleSelection)
        t.setEditTriggers(QAbstractItemView.NoEditTriggers)
        t.setWordWrap(True)
        t.setFocusPolicy(Qt.StrongFocus)
        t.setStyleSheet("QTableWidget { border:none; border-top:1px solid #DDE2EA; border-radius:0; }")
        h = t.horizontalHeader()
        h.setSectionResizeMode(0, QHeaderView.Fixed)
        t.setColumnWidth(0, 104)
        h.setSectionResizeMode(1, QHeaderView.ResizeToContents)
        h.setSectionResizeMode(2, QHeaderView.Stretch)
        h.setSectionResizeMode(3, QHeaderView.ResizeToContents)
        for r, c in enumerate(self.checks):
            t.setCellWidget(r, 0, badge_cell(c[2]))
            name = QTableWidgetItem(c[1])
            f2 = name.font()
            f2.setBold(True)
            name.setFont(f2)
            t.setItem(r, 1, name)
            text = c[3] + (f"\n→ {c[4]}" if c[4] else "")
            item = QTableWidgetItem(text)
            if c[2] in ("CRIT", "WARN"):
                item.setForeground(Qt.black)
            t.setItem(r, 2, item)
            el = QTableWidgetItem(c[9])
            el.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            t.setItem(r, 3, el)
        t.resizeRowsToContents()
        for r in range(t.rowCount()):
            t.setRowHeight(r, max(46, t.rowHeight(r) + 12))
        t.setMinimumHeight(sum(t.rowHeight(r) for r in range(t.rowCount())) + 40)
        t.currentCellChanged.connect(lambda row, *_: self._show(row))
        lay.addWidget(t)
        return f

    def _detail(self):
        f, lay = card((20, 18, 20, 18), 8)
        self.d_kind = label("", "Small")
        self.d_title = label("")
        self.d_title.setStyleSheet("font-size:18px; font-weight:800;")
        self.d_badge_row = QHBoxLayout()
        self.d_summary = label("", wrap=True)
        self.d_todo = label("", wrap=True)
        self.d_todo.setStyleSheet("background:#FDECEA; color:#7A1A12; border-radius:6px; padding:10px;")
        self.d_what = label("", "Muted", wrap=True)
        self.d_crit = label("", wrap=True)
        self.d_detail = label("", wrap=True)
        self.sql_btn = QPushButton("실행한 SQL 보기 ▾")
        self.sql_btn.setObjectName("Link")
        self.sql = QPlainTextEdit()
        self.sql.setObjectName("Code")
        self.sql.setReadOnly(True)
        self.sql.setMinimumHeight(110)
        self.sql.hide()
        self.sql_btn.clicked.connect(self._toggle_sql)
        lay.addWidget(self.d_kind)
        lay.addWidget(self.d_title)
        lay.addLayout(self.d_badge_row)
        lay.addWidget(self.d_summary)
        lay.addWidget(self.d_todo)
        lay.addWidget(label("무엇을 보나요", "CardTitle"))
        lay.addWidget(self.d_what)
        lay.addWidget(label("판정 기준", "CardTitle"))
        lay.addWidget(self.d_crit)
        lay.addWidget(label("이번 결과 상세", "CardTitle"))
        lay.addWidget(self.d_detail)
        lay.addWidget(self.sql_btn, 0, Qt.AlignLeft)
        lay.addWidget(self.sql)
        lay.addWidget(label("읽기 전용 조회(SELECT) 1회만 실행했습니다.", "Small"))
        lay.addStretch()
        return f

    def _show(self, row):
        if row < 0:
            return
        c = self.checks[row]
        self.d_kind.setText(f"항목 설명 · {c[0]}")
        self.d_title.setText(c[1])
        while self.d_badge_row.count():
            it = self.d_badge_row.takeAt(0)
            if it.widget():
                it.widget().deleteLater()
        self.d_badge_row.addWidget(badge(c[2]))
        self.d_badge_row.addStretch()
        self.d_summary.setText(c[3])
        self.d_todo.setVisible(bool(c[4]))
        if c[4]:
            bg, fg = ("#FDECEA", "#7A1A12") if c[2] == "CRIT" else ("#FFF6DB", "#5C3B00")
            self.d_todo.setStyleSheet(f"background:{bg}; color:{fg}; border-radius:6px; padding:10px;")
            self.d_todo.setText(f"<b>다음에 할 일</b><br>{c[4]}")
        self.d_what.setText(c[5])
        self.d_crit.setText("<br>".join(f"<b>{a}</b> &nbsp; {b}" for a, b in c[6]))
        self.d_detail.setText("<br>".join("• " + x for x in c[7]) if c[7] else "추가 상세 없음")
        self.sql.setPlainText(c[8])

    def _toggle_sql(self):
        show = not self.sql.isVisible()
        self.sql.setVisible(show)
        self.sql_btn.setText("실행한 SQL 숨기기 ▴" if show else "실행한 SQL 보기 ▾")

    def _export(self, kind, default):
        path, _ = QFileDialog.getSaveFileName(self, f"{kind} 저장", default)
        if path:
            QMessageBox.information(self, "저장 (예시)",
                                    f"{kind} 를 저장하는 기능은 다음 단계에서 연결합니다.\n"
                                    "리포트에는 패스워드·접속 문자열이 들어가지 않습니다.")

    def run_check(self):
        """외관 단계: 실제 조회 대신 항목을 하나씩 도는 모습을 보여준다."""
        self.run_btn.setEnabled(False)
        self.progress_box.show()
        self.progress.setValue(0)
        self._i = 0
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(180)

    def _tick(self):
        if self._i >= len(self.checks):
            self._timer.stop()
            self.progress_text.setText("점검 완료 · 12개 항목 · 3.3초 (예시 결과)")
            self.run_btn.setEnabled(True)
            QTimer.singleShot(1500, self.progress_box.hide)
            return
        self.progress_text.setText(f"점검 중… {self._i + 1}/12  {self.checks[self._i][1]}")
        self._i += 1
        self.progress.setValue(self._i)
