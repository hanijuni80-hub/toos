"""일일점검: 항목 선택(체크박스, 보고서 순서) → 실행 → 결과 확인·판정 수정 → 워드 보고서."""
import datetime as dt

from PySide6.QtCore import QObject, Qt, QThread, Signal
from PySide6.QtWidgets import (
    QAbstractItemView, QComboBox, QDialog, QDialogButtonBox, QFileDialog, QFormLayout, QHBoxLayout, QHeaderView,
    QLineEdit, QMessageBox, QPlainTextEdit, QProgressBar, QPushButton, QSplitter, QTableWidget, QTableWidgetItem,
    QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget,
)

from . import catalog, report_docx, runner, theme
from .catalog import BY_ID, ITEMS, KIND_LABEL
from .runner import ABNORMAL, ERROR, NORMAL, SKIPPED
from .widgets import badge_cell, card, chip, label, page_header

STATUS_CODE = {NORMAL: "OK", ABNORMAL: "CRIT", SKIPPED: "INFO", ERROR: "ERROR"}
STATUS_KO = {NORMAL: "정상", ABNORMAL: "이상", SKIPPED: "제외", ERROR: "점검 불가"}
KIND_COLOR = {"db": ("#1F4BB8", "#E8EEFB"), "ssh": ("#6B3FA0", "#F1E9FB"), "pc": ("#3D5A3D", "#E4F1E4")}


def status_chip(st: str) -> QWidget:
    code = STATUS_CODE[st]
    _, _, fg, bg = theme.STATUS[code]
    w = QWidget()
    lay = QHBoxLayout(w)
    lay.setContentsMargins(6, 0, 6, 0)
    lay.addWidget(chip(f"{STATUS_KO[st]} {st}", fg, bg))
    lay.addStretch()
    return w


class Worker(QObject):
    progress = Signal(int, int, str)
    done = Signal(object)
    failed = Signal(str)

    def __init__(self, profile, ids, db_pw, ssh_pw):
        super().__init__()
        self.args = (profile, ids, db_pw, ssh_pw)

    def run(self):
        try:
            rep = runner.run(*self.args, progress=lambda i, n, t: self.progress.emit(i, n, t))
            self.done.emit(rep)
        except Exception as e:
            self.failed.emit(str(e)[:400])
        finally:
            self.args = None


class PasswordDialog(QDialog):
    def __init__(self, parent, need_db, need_ssh, profile):
        super().__init__(parent)
        self.setWindowTitle("패스워드 입력")
        lay = QVBoxLayout(self)
        lay.addWidget(label("저장된 패스워드가 없습니다. 이번 점검에만 쓰고 저장하지 않습니다.", wrap=True))
        form = QFormLayout()
        self.db = self.ssh = None
        if need_db:
            self.db = QLineEdit()
            self.db.setEchoMode(QLineEdit.Password)
            form.addRow(f"DB ({profile.user})", self.db)
        if need_ssh:
            self.ssh = QLineEdit()
            self.ssh.setEchoMode(QLineEdit.Password)
            form.addRow(f"SSH ({profile.ssh_user})", self.ssh)
        lay.addLayout(form)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)


class DailyPage(QWidget):
    def __init__(self, store, current_profile):
        super().__init__()
        self.store = store
        self.current_profile = current_profile  # () -> Profile
        self.report = None
        self.thread = None
        root = QVBoxLayout(self)
        root.setContentsMargins(28, 24, 28, 20)
        root.setSpacing(14)

        head = QHBoxLayout()
        head.addWidget(page_header("일일점검", "점검할 항목을 고르고 실행하세요. 순서는 보고서 순서와 같습니다. 결과는 워드 보고서로 저장할 수 있습니다."), 1)
        self.save_btn = QPushButton("워드 보고서 저장")
        self.save_btn.setEnabled(False)
        self.save_btn.setMinimumHeight(40)
        self.save_btn.clicked.connect(self.save_report)
        self.run_btn = QPushButton("점검 실행")
        self.run_btn.setObjectName("Primary")
        self.run_btn.setMinimumHeight(40)
        self.run_btn.clicked.connect(self.run_check)
        head.addWidget(self.save_btn, 0, Qt.AlignTop)
        head.addWidget(self.run_btn, 0, Qt.AlignTop)
        root.addLayout(head)

        self.progress_text = label("", "Muted")
        self.progress = QProgressBar()
        self.progress.setTextVisible(False)
        self.progress.setFixedHeight(8)
        self.progress_text.hide()
        self.progress.hide()
        root.addWidget(self.progress_text)
        root.addWidget(self.progress)

        split = QSplitter(Qt.Horizontal)
        split.setChildrenCollapsible(False)
        split.addWidget(self._checklist())
        split.addWidget(self._results())
        split.setSizes([380, 950])
        root.addWidget(split, 1)

    # ── 왼쪽: 점검 항목 체크리스트 ─────────────────────────────────────
    def _checklist(self):
        f, lay = card((0, 14, 0, 12), 8)
        top = QHBoxLayout()
        top.setContentsMargins(16, 0, 16, 0)
        top.addWidget(label("점검 항목", "CardTitle"))
        self.count_lbl = label("", "Small")
        top.addWidget(self.count_lbl)
        top.addStretch()
        lay.addLayout(top)
        btns = QHBoxLayout()
        btns.setContentsMargins(16, 0, 16, 0)
        for text, fn in [("전체 선택", lambda: self._set_all(True)), ("전체 해제", lambda: self._set_all(False)),
                         ("기본값", self._set_default)]:
            b = QPushButton(text)
            b.clicked.connect(fn)
            btns.addWidget(b)
        btns.addStretch()
        lay.addLayout(btns)

        t = QTreeWidget()
        self.tree = t
        t.setColumnCount(3)
        t.setHeaderLabels(["#  점검 항목", "대상", ""])
        t.setRootIsDecorated(False)
        t.setIndentation(8)
        t.setUniformRowHeights(True)
        t.setStyleSheet("QTreeWidget { border:none; border-top:1px solid #DDE2EA; } QTreeWidget::item { padding: 5px 2px; }")
        t.header().setSectionResizeMode(0, QHeaderView.Stretch)
        t.header().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        t.header().setSectionResizeMode(2, QHeaderView.ResizeToContents)
        saved = self.store.settings.get("checks")
        self.tree_items = {}
        groups = [("basic", "기본 점검"), ("detail", "상세 점검")]
        n = 0
        for sec, title in groups:
            g = QTreeWidgetItem([title])
            g.setFlags(Qt.ItemIsEnabled | Qt.ItemIsUserCheckable | Qt.ItemIsAutoTristate)
            font = g.font(0)
            font.setBold(True)
            g.setFont(0, font)
            t.addTopLevelItem(g)
            for it in ITEMS:
                if it.section != sec:
                    continue
                n += 1
                c = QTreeWidgetItem([f"{n:>2}.  {it.title_ko}", KIND_LABEL[it.kind], ""])
                c.setFlags(Qt.ItemIsEnabled | Qt.ItemIsUserCheckable | Qt.ItemIsSelectable)
                on = (it.id in saved) if saved is not None else it.default_on
                c.setCheckState(0, Qt.Checked if on else Qt.Unchecked)
                tip = f"{it.title}\n{it.note or it.details}"
                if not it.default_on:
                    c.setText(2, "기본 제외")
                    c.setForeground(2, Qt.darkGray)
                c.setToolTip(0, tip)
                c.setData(0, Qt.UserRole, it.id)
                fg, _ = KIND_COLOR[it.kind]
                c.setForeground(1, Qt.GlobalColor.darkBlue if it.kind == "db" else Qt.GlobalColor.darkMagenta if it.kind == "ssh" else Qt.GlobalColor.darkGreen)
                g.addChild(c)
                self.tree_items[it.id] = c
            g.setExpanded(True)
        t.itemChanged.connect(self._changed)
        lay.addWidget(t, 1)
        lay.addWidget(label("  대상: DB = Oracle 조회 · SSH = 서버 명령(접속 관리에서 SSH 입력) · PC = 이 PC 에서 확인", "Small"))
        self._update_count()
        return f

    def selected_ids(self):
        return [i.id for i in ITEMS if self.tree_items[i.id].checkState(0) == Qt.Checked]

    def _set_all(self, on):
        for c in self.tree_items.values():
            c.setCheckState(0, Qt.Checked if on else Qt.Unchecked)

    def _set_default(self):
        for i in ITEMS:
            self.tree_items[i.id].setCheckState(0, Qt.Checked if i.default_on else Qt.Unchecked)

    def _changed(self, item, col):
        if item.data(0, Qt.UserRole):
            self._update_count()
            self.store.settings["checks"] = self.selected_ids()
            self.store.save()

    def _update_count(self):
        self.count_lbl.setText(f"{len(self.selected_ids())} / {len(ITEMS)}개 선택")

    # ── 오른쪽: 결과 ─────────────────────────────────────────────────
    def _results(self):
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(12)

        f, lay = card((0, 14, 0, 0), 8)
        top = QHBoxLayout()
        top.setContentsMargins(16, 0, 16, 0)
        top.addWidget(label("점검 결과", "CardTitle"))
        self.summary_lbl = label("아직 실행하지 않았습니다. 왼쪽에서 항목을 고르고 '점검 실행' 을 누르세요.", "Muted")
        top.addWidget(self.summary_lbl, 1)
        lay.addLayout(top)
        t = QTableWidget(0, 4)
        self.res = t
        t.setHorizontalHeaderLabels(["#", "점검 항목", "판정", "결과 요약"])
        t.verticalHeader().hide()
        t.setShowGrid(False)
        t.setSelectionBehavior(QAbstractItemView.SelectRows)
        t.setSelectionMode(QAbstractItemView.SingleSelection)
        t.setEditTriggers(QAbstractItemView.NoEditTriggers)
        t.setStyleSheet("QTableWidget { border:none; border-top:1px solid #DDE2EA; border-radius:0; }")
        h = t.horizontalHeader()
        h.setSectionResizeMode(0, QHeaderView.ResizeToContents)
        h.setSectionResizeMode(1, QHeaderView.ResizeToContents)
        h.setSectionResizeMode(2, QHeaderView.Fixed)
        t.setColumnWidth(2, 150)
        h.setSectionResizeMode(3, QHeaderView.Stretch)
        t.currentCellChanged.connect(lambda r, *_: self._show_detail(r))
        lay.addWidget(t, 1)
        v.addWidget(f, 1)

        d, dl = card((16, 12, 16, 12), 6)
        self.d_title = label("항목을 누르면 가져온 데이터가 여기에 나옵니다.", "CardTitle")
        self.d_note = label("", "Small", wrap=True)
        dl.addWidget(self.d_title)
        dl.addWidget(self.d_note)
        self.d_table = QTableWidget(0, 0)
        self.d_table.verticalHeader().hide()
        self.d_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.d_table.setAlternatingRowColors(True)
        self.d_table.horizontalHeader().setStretchLastSection(True)
        dl.addWidget(self.d_table, 1)
        v.addWidget(d, 1)

        return w

    # ── 실행 ─────────────────────────────────────────────────────────
    def run_check(self):
        p = self.current_profile()
        ids = self.selected_ids()
        if not p:
            QMessageBox.warning(self, "접속 없음", "위쪽 '대상 DB' 에서 점검할 접속을 고르세요.")
            return
        if not ids:
            QMessageBox.warning(self, "항목 없음", "점검할 항목을 하나 이상 고르세요.")
            return
        db_pw = ssh_pw = ""
        if not p.demo:
            need_ssh = p.ssh_enabled and any(BY_ID[i].kind == "ssh" for i in ids)
            db_pw = self.store.get_secret(f"{p.name}/db")
            ssh_pw = self.store.get_secret(f"{p.name}/ssh") if need_ssh else ""
            need_ssh_pw = need_ssh and not ssh_pw and p.ssh_auth == "password"
            if not db_pw or need_ssh_pw:
                dlg = PasswordDialog(self, not db_pw, need_ssh_pw, p)
                if dlg.exec() != QDialog.Accepted:
                    return
                db_pw = db_pw or (dlg.db.text() if dlg.db else "")
                ssh_pw = ssh_pw or (dlg.ssh.text() if dlg.ssh else "")
        self.run_btn.setEnabled(False)
        self.save_btn.setEnabled(False)
        self.progress.setRange(0, len(ids))
        self.progress.setValue(0)
        self.progress.show()
        self.progress_text.show()
        self.progress_text.setText(f"{p.name} 점검 시작…")
        self.thread = QThread(self)
        self.worker = Worker(p, ids, db_pw, ssh_pw)
        self.worker.moveToThread(self.thread)
        self.thread.started.connect(self.worker.run)
        self.worker.progress.connect(self._progress)
        self.worker.done.connect(self._done)
        self.worker.failed.connect(self._failed)
        self.worker.done.connect(self.thread.quit)
        self.worker.failed.connect(self.thread.quit)
        self.thread.start()

    def _progress(self, i, n, title):
        self.progress.setValue(i)
        self.progress_text.setText(f"점검 중… {i + 1}/{n}  {title}")

    def _failed(self, msg):
        self.run_btn.setEnabled(True)
        self.progress.hide()
        self.progress_text.setText("점검 실패: " + msg)

    def _done(self, rep):
        self.report = rep
        self.run_btn.setEnabled(True)
        self.save_btn.setEnabled(True)
        self.progress.setValue(self.progress.maximum())
        secs = (dt.datetime.now() - rep.started).total_seconds()
        self.progress_text.setText(f"점검 완료 · {len(rep.results)}개 항목 · {secs:.1f}초"
                                   + (" · 예시(DEMO) 데이터" if rep.profile.demo else ""))
        self._fill_results()
        if self.res.rowCount():
            self.res.selectRow(0)

    def _fill_results(self):
        rep = self.report
        t = self.res
        t.setRowCount(len(rep.results))
        order = {i.id: n for n, i in enumerate(ITEMS, 1)}
        for r, res in enumerate(rep.results):
            item = BY_ID[res.id]
            t.setItem(r, 0, QTableWidgetItem(str(order[res.id])))
            name = QTableWidgetItem(item.title_ko)
            f = name.font()
            f.setBold(True)
            name.setFont(f)
            t.setItem(r, 1, name)
            if item.section == "basic" and res.status in (NORMAL, ABNORMAL):
                cb = QComboBox()
                cb.addItems([f"정상 {NORMAL}", f"이상 {ABNORMAL}"])
                cb.setCurrentIndex(0 if res.status == NORMAL else 1)
                cb.setToolTip("자동 판정입니다. 담당자가 보고서에 쓸 판정을 바꿀 수 있습니다.")
                cb.currentIndexChanged.connect(lambda i, res=res: self._override(res, i))
                self._style_combo(cb, res.status)
                t.setCellWidget(r, 2, cb)
            else:
                t.setCellWidget(r, 2, status_chip(res.status))
            t.setItem(r, 3, QTableWidgetItem(res.summary))
            t.setRowHeight(r, 38)
        self._update_summary()

    def _style_combo(self, cb, st):
        _, _, fg, bg = theme.STATUS[STATUS_CODE[st]]
        cb.setStyleSheet(f"QComboBox {{ background:{bg}; color:{fg}; font-weight:700; padding:3px 8px; border-radius:4px; border:none; }}")

    def _override(self, res, idx):
        res.status = NORMAL if idx == 0 else ABNORMAL
        self._style_combo(self.sender(), res.status)
        self._update_summary()

    def _update_summary(self):
        cnt = {s: sum(1 for r in self.report.results if r.status == s) for s in (NORMAL, ABNORMAL, SKIPPED, ERROR)}
        parts = [f"정상 {cnt[NORMAL]}", f"이상 {cnt[ABNORMAL]}"]
        if cnt[SKIPPED]:
            parts.append(f"제외 {cnt[SKIPPED]}")
        if cnt[ERROR]:
            parts.append(f"점검 불가 {cnt[ERROR]}")
        changed = sum(1 for r in self.report.results if r.status != r.auto_status)
        self.summary_lbl.setText(" · ".join(parts) + (f" · 판정 수정 {changed}건" if changed else ""))

    def _show_detail(self, row):
        if not self.report or row < 0 or row >= len(self.report.results):
            return
        res = self.report.results[row]
        item = BY_ID[res.id]
        self.d_title.setText(f"{item.title_ko}  ·  {item.title}")
        note = item.note or item.details
        if res.status != res.auto_status:
            note += f"  (자동 판정 {res.auto_status} → 담당자 수정 {res.status})"
        self.d_note.setText(note)
        t = self.d_table
        cols = res.columns or ("결과",)
        rows = res.rows or [[res.summary]]
        t.clear()
        t.setColumnCount(len(cols))
        t.setRowCount(len(rows))
        t.setHorizontalHeaderLabels(list(cols))
        for r, rr in enumerate(rows):
            for c, v in enumerate(rr):
                it = QTableWidgetItem(str(v))
                s = str(v).replace(",", "").replace("%", "").replace(".", "", 1)
                if c > 0 and s.lstrip("-").isdigit():
                    it.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                t.setItem(r, c, it)
        t.resizeColumnsToContents()

    # ── 워드 보고서 ───────────────────────────────────────────────────
    def save_report(self):
        if not self.report:
            return
        dlg = ReportDialog(self, self.report, self.store)
        if dlg.exec() != QDialog.Accepted:
            return
        meta, comments = dlg.values()
        p = self.report.profile
        default = f"{p.name}_HealthCheck_Report_{meta['check_date'].replace('-', '')}.docx"
        path, _ = QFileDialog.getSaveFileName(self, "워드 보고서 저장", default, "Word 문서 (*.docx)")
        if not path:
            return
        if not path.lower().endswith(".docx"):
            path += ".docx"
        self.store.settings.update(report_title=meta["title"], analyst=meta["analyst"], client=meta["client"])
        self.store.save()
        try:
            report_docx.write(path, self.report, meta, comments)
        except PermissionError:
            QMessageBox.warning(self, "저장 실패", "파일이 열려 있거나 쓸 수 없는 위치입니다. 워드에서 파일을 닫고 다시 저장하세요.")
            return
        QMessageBox.information(self, "저장 완료", f"워드 보고서를 저장했습니다.\n{path}")


class ReportDialog(QDialog):
    """보고서 머리 정보(1장)와 Comments(4장)를 받는다."""

    def __init__(self, parent, report, store):
        super().__init__(parent)
        self.report = report
        self.setWindowTitle("워드 보고서 정보")
        self.setMinimumWidth(620)
        lay = QVBoxLayout(self)
        lay.setSpacing(10)
        lay.addWidget(label("워드 보고서 정보", "CardTitle"))
        lay.addWidget(label("보고서 1장(Health Check Information)과 4장(Comments)에 들어갑니다.", "Muted"))
        form = QFormLayout()
        form.setVerticalSpacing(8)
        self.title = QLineEdit(store.settings.get("report_title", "BESTCare Database Health Check Report"))
        self.customer = QLineEdit(report.profile.customer)
        self.client = QLineEdit(store.settings.get("client", ""))
        self.analyst = QLineEdit(store.settings.get("analyst", ""))
        self.date = QLineEdit(report.started.date().isoformat())
        for k, w in [("보고서 제목", self.title), ("Customer Name", self.customer), ("Client Name", self.client),
                     ("Analyst Name", self.analyst), ("Check Date", self.date)]:
            form.addRow(k, w)
        lay.addLayout(form)
        ch = QHBoxLayout()
        ch.addWidget(label("Comments", "CardTitle"))
        ch.addStretch()
        fill = QPushButton("이상 항목으로 채우기")
        fill.clicked.connect(self._fill)
        ch.addWidget(fill)
        lay.addLayout(ch)
        self.comments = QPlainTextEdit()
        self.comments.setPlaceholderText("비워 두면 '특이사항 없음' 으로 들어갑니다.")
        self.comments.setMinimumHeight(140)
        lay.addWidget(self.comments)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.button(QDialogButtonBox.Ok).setText("저장할 위치 고르기…")
        bb.button(QDialogButtonBox.Ok).setObjectName("Primary")
        bb.button(QDialogButtonBox.Cancel).setText("취소")
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)
        if any(r.status == ABNORMAL for r in report.results):
            self._fill()

    def _fill(self):
        lines = [f"- {BY_ID[r.id].title}: {r.summary}" for r in self.report.results if r.status == ABNORMAL]
        self.comments.setPlainText("\n".join(lines) if lines else "특이사항 없음")

    def values(self):
        meta = dict(title=self.title.text(), customer=self.customer.text(), client=self.client.text(),
                    analyst=self.analyst.text(), check_date=self.date.text())
        return meta, self.comments.toPlainText()
