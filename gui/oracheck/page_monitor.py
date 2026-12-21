"""실시간 모니터링 화면. 외관 단계에서는 예시 값이 조금씩 움직인다."""
import random

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QAbstractItemView, QButtonGroup, QFrame, QGridLayout, QHBoxLayout, QHeaderView, QPushButton,
    QScrollArea, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)

from . import sample_data as sd, theme
from .widgets import WAIT_CLASS_COLOR, HBar, Sparkline, card, chip, label, page_header


class MonitorPage(QWidget):
    def __init__(self):
        super().__init__()
        self.rng = random.Random(7)
        self.interval = 5
        self.left = self.interval
        self.paused = False
        self.series = []
        for m in sd.METRICS:
            v, s = m[3], m[4]
            vals = []
            for _ in range(30):
                v = max(0.0, v + self.rng.uniform(-s, s) * 0.5)
                vals.append(v)
            vals[-1] = m[3]
            self.series.append(vals)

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
        head.addWidget(page_header("실시간 모니터링",
                                   "지금 DB 가 얼마나 바쁜지, 무엇을 기다리는지 봅니다. 화면을 켜 둔 동안만 조회합니다."), 1)
        self.status = label("", "Muted")
        head.addWidget(self.status, 0, Qt.AlignVCenter)
        seg = QHBoxLayout()
        seg.setSpacing(0)
        self.iv_group = QButtonGroup(self)
        for i, s in enumerate([5, 10, 30]):
            b = QPushButton(f"{s}초")
            b.setObjectName("Seg")
            b.setCheckable(True)
            b.setChecked(i == 0)
            self.iv_group.addButton(b, s)
            seg.addWidget(b)
        self.iv_group.idClicked.connect(self._set_interval)
        head.addLayout(seg)
        self.pause_btn = QPushButton("❚❚  일시정지")
        self.pause_btn.clicked.connect(self._toggle_pause)
        head.addWidget(self.pause_btn)
        root.addLayout(head)

        root.addWidget(self._blocking_banner())
        root.addWidget(label("<b>시스템 지표</b> &nbsp;<span style='color:#5B6575'>최근 60초 평균 (V$SYSMETRIC) · 그래프는 최근 30회</span>"))
        root.addLayout(self._tiles())

        low = QHBoxLayout()
        low.setSpacing(16)
        low.addWidget(self._waits(), 2)
        low.addWidget(self._sessions(), 3)
        root.addLayout(low)
        root.addWidget(label("갱신할 때마다 가벼운 조회(SELECT) 4개만 실행합니다 · 출처 V$SYSMETRIC, V$SESSION (추가 라이선스 불필요) · 예시 데이터", "Small"))

        self.timer = QTimer(self)
        self.timer.timeout.connect(self._second)
        self.timer.start(1000)
        self._update_status()

    def _blocking_banner(self):
        f = QFrame()
        f.setObjectName("Banner")
        f.setStyleSheet("#Banner { background:#FDECEA; border:1px solid #F4B4AC; border-radius:10px; }")
        lay = QHBoxLayout(f)
        lay.setContentsMargins(18, 12, 18, 12)
        lay.addWidget(chip("위험 CRIT", "#FFFFFF", "#B42318"), 0, Qt.AlignTop)
        txt = QVBoxLayout()
        txt.setSpacing(2)
        t = label("락 대기(블로킹) 2개 세션 — 7분 12초째 대기 중")
        t.setStyleSheet("font-weight:800; color:#7A1A12; font-size:14px;")
        txt.addWidget(t)
        txt.addWidget(label("SID 1187, 1203 (APP_USER) 이 SID 845 (APP_USER) 가 잡은 행 잠금을 기다립니다. 300초 이상이라 위험입니다.", wrap=True))
        d = label("→ SID 845 를 쓰는 업무 담당자에게 작업 완료(커밋/롤백) 여부를 확인하세요.")
        d.setStyleSheet("font-weight:700; color:#7A1A12;")
        txt.addWidget(d)
        lay.addLayout(txt, 1)
        lay.addWidget(label("이 도구는 세션을 종료하지 않습니다(읽기 전용).\n종료가 필요하면 DBA 에게 요청하세요.", "Small"))
        return f

    def _tiles(self):
        grid = QGridLayout()
        grid.setSpacing(12)
        self.tile_widgets = []
        for i, m in enumerate(sd.METRICS):
            f, lay = card((16, 12, 16, 12), 2)
            lay.addWidget(label(f"<b>{m[0]}</b>"))
            lay.addWidget(label(m[1], "Small"))
            val = label("")
            val.setStyleSheet(f"font-family:{theme.MONO}; font-size:24px; font-weight:800;")
            lay.addWidget(val)
            sp = Sparkline(self.series[i])
            lay.addWidget(sp)
            rng = label("", "Small")
            lay.addWidget(rng)
            lay.addWidget(label(m[5], "Small", wrap=True))
            grid.addWidget(f, i // 4, i % 4)
            self.tile_widgets.append((val, sp, rng))
        self._paint_tiles()
        return grid

    def _fmt(self, v, unit):
        s = f"{v:,.0f}" if v >= 1000 else f"{v:,.1f}"
        return f"{s} <span style='font-size:12px; color:{theme.MUTED}; font-weight:400'>{unit}</span>"

    def _paint_tiles(self):
        for (val, sp, rng), m, vals in zip(self.tile_widgets, sd.METRICS, self.series):
            val.setText(self._fmt(vals[-1], m[2]))
            sp.set_values(vals)
            rng.setText(f"최저 {min(vals):,.1f} · 최고 {max(vals):,.1f}")

    def _waits(self):
        f, lay = card()
        lay.addWidget(label("활성 세션은 무엇을 기다리나", "CardTitle"))
        total = sum(w[2] for w in sd.WAIT_EVENTS)
        lay.addWidget(label(f"지금 일하는 세션 {total}개를 대기 이벤트별로 묶었습니다 (V$SESSION, 상위 8개)", "Small", wrap=True))
        for ev, wc, n, desc in sd.WAIT_EVENTS:
            row = QHBoxLayout()
            row.addWidget(label(ev, "Mono"), 1)
            color = WAIT_CLASS_COLOR.get(wc, "#5B6575")
            row.addWidget(chip(wc, "#FFFFFF", color))
            row.addWidget(label(f"<b>{n}</b>"))
            lay.addLayout(row)
            lay.addWidget(HBar(n / total * 2.2, color))
            lay.addWidget(label(desc, "Small"))
        lay.addStretch()
        return f

    def _sessions(self):
        f, lay = card((0, 14, 0, 0), 8)
        hdr = QVBoxLayout()
        hdr.setContentsMargins(18, 0, 18, 0)
        hdr.addWidget(label("오래 실행 중인 활성 세션 상위 10", "CardTitle"))
        hdr.addWidget(label("현재 호출을 시작한 뒤 지난 시간(LAST_CALL_ET) 순", "Small"))
        lay.addLayout(hdr)
        t = QTableWidget(len(sd.SESSIONS), 5)
        t.setHorizontalHeaderLabels(["SID", "사용자", "SQL_ID", "실행 시간", "지금 하는 일 (대기 이벤트)"])
        t.verticalHeader().hide()
        t.setShowGrid(False)
        t.setEditTriggers(QAbstractItemView.NoEditTriggers)
        t.setSelectionBehavior(QAbstractItemView.SelectRows)
        t.setStyleSheet("QTableWidget { border:none; border-top:1px solid #DDE2EA; border-radius:0; }")
        h = t.horizontalHeader()
        for c in range(4):
            h.setSectionResizeMode(c, QHeaderView.ResizeToContents)
        h.setSectionResizeMode(4, QHeaderView.Stretch)
        for r, (sid, user, sqlid, secs, ev) in enumerate(sd.SESSIONS):
            m, s = divmod(secs, 60)
            hh, m = divmod(m, 60)
            dur = f"{secs:,}초" + (f"  ({hh}시간 {m}분)" if hh else f"  ({m}분 {s}초)" if m else "")
            vals = [str(sid), user, sqlid, dur, ev + ("   ← SID 845 가 막음" if "row lock" in ev else "")]
            for c, v in enumerate(vals):
                it = QTableWidgetItem(v)
                if c in (0, 2):
                    it.setFont(self._mono())
                if c == 3:
                    it.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                if "row lock" in ev:
                    it.setBackground(Qt.transparent)
                    it.setForeground(Qt.darkRed)
                t.setItem(r, c, it)
            t.setRowHeight(r, 40)
        t.setMinimumHeight(40 * len(sd.SESSIONS) + 42)
        lay.addWidget(t)
        return f

    def _mono(self):
        from PySide6.QtGui import QFont
        f = QFont("Consolas")
        f.setStyleHint(QFont.Monospace)
        return f

    def _set_interval(self, s):
        self.interval = s
        self.left = s
        self._update_status()

    def _toggle_pause(self):
        self.paused = not self.paused
        self.pause_btn.setText("▶  다시 시작" if self.paused else "❚❚  일시정지")
        self._update_status()

    def _update_status(self):
        if self.paused:
            self.status.setText("● 일시정지됨 · 마지막 갱신 값 표시 중")
        else:
            self.status.setText(f"<span style='color:#2E7D5B'>●</span> {self.interval}초마다 갱신 · 다음 갱신 {self.left}초 후")

    def _second(self):
        if self.paused:
            return
        self.left -= 1
        if self.left <= 0:
            self.left = self.interval
            for vals, m in zip(self.series, sd.METRICS):
                vals.append(max(0.0, vals[-1] + self.rng.uniform(-m[4], m[4]) * 0.5))
                del vals[0]
            if self.isVisible():
                self._paint_tiles()
        self._update_status()
