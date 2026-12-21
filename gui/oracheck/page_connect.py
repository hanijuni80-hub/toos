"""접속 관리: DB 접속 정보 + 서버(SSH) 접속 정보 입력·저장, 연결 테스트, 점검 계정 만들기 마법사."""
from PySide6.QtCore import QObject, Qt, QThread, Signal
from PySide6.QtWidgets import (
    QButtonGroup, QCheckBox, QComboBox, QDialog, QFileDialog, QFormLayout, QFrame, QGridLayout, QHBoxLayout,
    QLineEdit, QMessageBox, QPlainTextEdit, QPushButton, QRadioButton, QScrollArea, QSpinBox, QStackedWidget,
    QVBoxLayout, QWidget,
)

from . import catalog, runner, theme
from .profiles import Profile
from .widgets import card, chip, label, page_header

ENV_CHIP = {"운영": ("#FFFFFF", "#B42318"), "검증": ("#6B4400", "#FFE8A3"), "개발": ("#14632C", "#DDF5E3"),
            "예시": (theme.ACCENT, theme.ACCENT_SOFT)}


def field(form: QFormLayout, title: str, w: QWidget, help_text: str = ""):
    box = QWidget()
    v = QVBoxLayout(box)
    v.setContentsMargins(0, 0, 0, 0)
    v.setSpacing(3)
    v.addWidget(w)
    if help_text:
        v.addWidget(label(help_text, "Small", wrap=True))
    form.addRow(label(title), box)
    return box


def password_box(placeholder="입력해도 화면에 표시되지 않습니다") -> QLineEdit:
    e = QLineEdit()
    e.setEchoMode(QLineEdit.Password)
    e.setPlaceholderText(placeholder)
    e.setContextMenuPolicy(Qt.NoContextMenu)  # 복사·끌어내기 막기
    e.setDragEnabled(False)
    return e


def hrow(*widgets, stretch_first=True):
    w = QWidget()
    h = QHBoxLayout(w)
    h.setContentsMargins(0, 0, 0, 0)
    for i, x in enumerate(widgets):
        if isinstance(x, str):
            h.addWidget(label(x))
        else:
            h.addWidget(x, 1 if (i == 0 and stretch_first) else 0)
    return w


class ClickFrame(QFrame):
    clicked = Signal()

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.clicked.emit()
        super().mouseReleaseEvent(e)


class TestWorker(QObject):
    done = Signal(list)

    def __init__(self, profile, db_pw, ssh_pw):
        super().__init__()
        self.args = (profile, db_pw, ssh_pw)

    def run(self):
        p, db_pw, ssh_pw = self.args
        self.args = None
        out = []
        ctx = runner.Context(p, db_pw, ssh_pw)
        try:
            try:
                v = ctx.query("SELECT banner FROM v$version WHERE ROWNUM = 1")
                out.append((True, f"DB 연결 성공 · {v[0][0] if v else ''}"))
            except Exception as e:
                out.append((False, f"DB 연결 실패 · {str(e)[:200]}"))
            if p.ssh_enabled:
                try:
                    u = ctx.ssh("uname -n").strip()
                    out.append((True, f"SSH 연결 성공 · {u}"))
                except Exception as e:
                    out.append((False, str(e)[:200]))
        finally:
            ctx.close()
        self.done.emit(out)


class ConnectPage(QWidget):
    open_check = Signal(str)
    profiles_changed = Signal()

    def __init__(self, store):
        super().__init__()
        self.store = store
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        inner = QWidget()
        root = QVBoxLayout(inner)
        root.setContentsMargins(28, 24, 28, 28)
        root.setSpacing(18)
        scroll.setWidget(inner)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(scroll)

        root.addWidget(page_header(
            "OraCheck 에 오신 것을 환영합니다",
            "점검할 Oracle DB 를 한 번 등록하면, 다음부터는 '일일점검' 에서 '점검 실행' 만 누르면 됩니다."))
        root.addLayout(self._steps())

        body = QHBoxLayout()
        body.setSpacing(18)
        body.addWidget(self._form(), 3)
        right = QVBoxLayout()
        right.setSpacing(18)
        self.profiles_box, self.profiles_lay = card()
        right.addWidget(self.profiles_box)
        right.addWidget(self._account_help())
        right.addStretch()
        body.addLayout(right, 2)
        root.addLayout(body)
        root.addStretch()
        self._render_profiles()

    def _steps(self):
        row = QHBoxLayout()
        row.setSpacing(12)
        steps = [("1", "접속 등록", "DB 주소·점검 계정, 서버 점검을 하려면 SSH 정보까지 입력합니다.", True),
                 ("2", "점검", "'일일점검' 에서 항목을 고르고 '점검 실행' 을 누릅니다.", False),
                 ("3", "보고서", "결과를 확인하고 판정을 고친 뒤 워드 보고서로 저장합니다.", False)]
        for n, t, d, cur in steps:
            f, lay = card((16, 12, 16, 12), 4)
            if cur:
                f.setStyleSheet(f"#Card {{ border: 2px solid {theme.ACCENT}; }}")
            top = QHBoxLayout()
            num = label(n)
            num.setFixedSize(26, 26)
            num.setAlignment(Qt.AlignCenter)
            bg, fg = (theme.ACCENT, "white") if cur else ("#E6EAF0", theme.TEXT)
            num.setStyleSheet(f"background:{bg}; color:{fg}; border-radius:13px; font-weight:700;")
            top.addWidget(num)
            top.addWidget(label(t, "CardTitle"))
            top.addStretch()
            lay.addLayout(top)
            lay.addWidget(label(d, "Muted", wrap=True))
            row.addWidget(f, 1)
        return row

    def _form(self):
        f, lay = card((22, 18, 22, 20), 12)
        head = QHBoxLayout()
        self.form_title = label("새 접속 등록", "CardTitle")
        head.addWidget(self.form_title)
        head.addStretch()
        new = QPushButton("새로 입력")
        new.clicked.connect(lambda: self.load(Profile(name="")))
        head.addWidget(new)
        lay.addLayout(head)
        lay.addWidget(label("이미 있는 점검용 계정(예: ORAMON)의 정보를 입력하세요. 계정이 없으면 오른쪽 '점검 계정 만들기' 를 쓰세요. "
                            "모르는 값은 DBA 에게 \"호스트, 포트, 서비스 이름\" 을 물어보세요.", "Muted", wrap=True))

        lay.addWidget(label("DB 접속", "CardTitle"))
        form = QFormLayout()
        form.setLabelAlignment(Qt.AlignRight | Qt.AlignVCenter)
        form.setHorizontalSpacing(14)
        form.setVerticalSpacing(10)
        self.name = QLineEdit()
        self.env = QComboBox()
        self.env.addItems(["운영", "검증", "개발"])
        field(form, "프로필 이름", hrow(self.name, "구분", self.env), "화면과 보고서 파일 이름에 쓰입니다.")
        self.customer = QLineEdit()
        field(form, "고객명", self.customer, "보고서의 Customer Name")
        self.host = QLineEdit()
        self.port = QSpinBox()
        self.port.setRange(1, 65535)
        self.port.setFixedWidth(100)
        field(form, "호스트", hrow(self.host, "포트", self.port), "서버 이름 또는 IP · 포트는 보통 1521")
        self.service = QLineEdit()
        field(form, "서비스 이름", self.service, "SERVICE_NAME (SID 아님)")
        self.user = QLineEdit()
        self.pw = password_box("저장된 패스워드가 있으면 비워 두세요")
        field(form, "점검용 계정", hrow(self.user, "패스워드", self.pw, stretch_first=False),
              "조회 권한만 있는 전용 계정을 권장합니다. SYS·SYSTEM 은 쓰지 마세요.")
        self.tcps = QCheckBox("TCPS(TLS) 암호화 연결 사용 (서버에 TCPS 리스너가 있어야 함, 포트 보통 2484)")
        form.addRow(label(""), self.tcps)
        lay.addLayout(form)

        cl = QFrame()
        cl.setObjectName("ClientBox")
        cl.setStyleSheet(f"#ClientBox {{ border:1px solid {theme.BORDER}; border-radius:8px; background:#F7F9FC; }}")
        cll = QVBoxLayout(cl)
        cll.setContentsMargins(14, 10, 14, 10)
        cll.setSpacing(6)
        crow = QHBoxLayout()
        crow.addWidget(label("<b>접속 방식</b>"))
        self.client_mode = QComboBox()
        self.client_mode.addItem("자동 (Oracle Client 가 있으면 사용)", "auto")
        self.client_mode.addItem("Oracle Client 사용 (11g 등)", "thick")
        self.client_mode.addItem("기본 방식 (설치 불필요, 12.1 이상)", "thin")
        i = self.client_mode.findData(self.store.settings.get("client_mode", "auto"))
        self.client_mode.setCurrentIndex(max(0, i))
        self.client_mode.currentIndexChanged.connect(self._client_mode_changed)
        crow.addWidget(self.client_mode)
        crow.addStretch()
        cll.addLayout(crow)
        self.client_info = label("", "Small", wrap=True)
        cll.addWidget(self.client_info)
        lay.addWidget(cl)
        self._client_mode_changed()

        line = QFrame()
        line.setFrameShape(QFrame.HLine)
        line.setStyleSheet(f"color:{theme.BORDER};")
        lay.addWidget(line)
        sh = QHBoxLayout()
        sh.addWidget(label("서버 접속 (SSH)", "CardTitle"))
        self.ssh_on = QCheckBox("서버 점검 사용 (파일시스템·리스너·Export 로그)")
        sh.addWidget(self.ssh_on)
        sh.addStretch()
        lay.addLayout(sh)
        self.ssh_box = QWidget()
        sform = QFormLayout(self.ssh_box)
        sform.setContentsMargins(0, 0, 0, 0)
        sform.setLabelAlignment(Qt.AlignRight | Qt.AlignVCenter)
        sform.setHorizontalSpacing(14)
        sform.setVerticalSpacing(10)
        self.ssh_host = QLineEdit()
        self.ssh_host.setPlaceholderText("비우면 DB 호스트와 같음")
        self.ssh_port = QSpinBox()
        self.ssh_port.setRange(1, 65535)
        self.ssh_port.setFixedWidth(100)
        field(sform, "SSH 호스트", hrow(self.ssh_host, "포트", self.ssh_port))
        self.ssh_user = QLineEdit()
        self.ssh_auth = QComboBox()
        self.ssh_auth.addItems(["패스워드", "키 파일"])
        field(sform, "SSH 계정", hrow(self.ssh_user, "인증", self.ssh_auth), "보통 oracle 계정 (lsnrctl 을 실행할 수 있어야 함)")
        self.ssh_pw = password_box("SSH 패스워드 (키 파일이면 키 암호)")
        self.ssh_key = QLineEdit()
        self.ssh_key.setPlaceholderText("키 파일 경로 (예: C:\\Users\\me\\.ssh\\id_rsa)")
        browse = QPushButton("찾기…")
        browse.clicked.connect(self._browse_key)
        self.key_row = field(sform, "키 파일", hrow(self.ssh_key, browse))
        field(sform, "SSH 패스워드", self.ssh_pw)
        self.export_dir = QLineEdit()
        self.export_dir.setPlaceholderText("예: /backup/export  (비우면 Export 백업 점검은 '제외')")
        field(sform, "Export 로그 폴더", self.export_dir, "가장 최근 .log 파일의 마지막 줄로 정상 종료 여부를 봅니다.")
        lay.addWidget(self.ssh_box)
        self.ssh_on.toggled.connect(self.ssh_box.setVisible)
        self.ssh_auth.currentIndexChanged.connect(lambda i: self.key_row.setVisible(i == 1))

        note = QFrame()
        note.setObjectName("Note")
        note.setStyleSheet(f"#Note {{ background:{theme.ACCENT_SOFT}; border-radius:8px; }}")
        nl = QVBoxLayout(note)
        nl.setContentsMargins(14, 10, 14, 10)
        nl.addWidget(label("<b>패스워드는 어디에도 글자로 남지 않습니다.</b> 설정 파일·로그·보고서에 쓰지 않고, "
                           "Windows 자격 증명 관리자에 암호화해 보관합니다. 이 PC 의 내 Windows 계정에서만 꺼낼 수 있습니다.", wrap=True))
        lay.addWidget(note)

        self.test_result = label("", wrap=True)
        self.test_result.hide()
        lay.addWidget(self.test_result)
        btns = QHBoxLayout()
        self.test_btn = QPushButton("연결 테스트")
        self.test_btn.clicked.connect(self._test)
        save = QPushButton("저장")
        save.clicked.connect(lambda: self._save(False))
        go = QPushButton("저장하고 점검으로")
        go.setObjectName("Primary")
        go.clicked.connect(lambda: self._save(True))
        btns.addWidget(self.test_btn)
        btns.addStretch()
        btns.addWidget(save)
        btns.addWidget(go)
        lay.addLayout(btns)
        self.load(Profile(name=""))
        return f

    def _client_mode_changed(self, *_):
        from . import oraclient
        mode = self.client_mode.currentData()
        if self.store.settings.get("client_mode", "auto") != mode:
            self.store.settings["client_mode"] = mode
            self.store.save()
        if oraclient.state()["decided"] and oraclient.SETTING != mode:
            self.client_info.setText(oraclient.describe() + "  ·  바꾼 접속 방식은 OraCheck 를 다시 시작하면 적용됩니다.")
        else:
            oraclient.SETTING = mode
            self.client_info.setText(oraclient.describe(mode))

    def _browse_key(self):
        path, _ = QFileDialog.getOpenFileName(self, "SSH 키 파일 선택")
        if path:
            self.ssh_key.setText(path)

    def load(self, p: Profile):
        self.form_title.setText(f"접속 수정 · {p.name}" if p.name else "새 접속 등록")
        self.name.setText(p.name)
        self.name.setReadOnly(bool(p.name))
        self.env.setCurrentText(p.env if p.env in ("운영", "검증", "개발") else "운영")
        self.customer.setText(p.customer)
        self.host.setText(p.host)
        self.port.setValue(p.port or 1521)
        self.service.setText(p.service)
        self.user.setText(p.user or "ORAMON")
        self.pw.clear()
        self.tcps.setChecked(p.protocol == "tcps")
        self.ssh_on.setChecked(p.ssh_enabled)
        self.ssh_box.setVisible(p.ssh_enabled)
        self.ssh_host.setText(p.ssh_host)
        self.ssh_port.setValue(p.ssh_port or 22)
        self.ssh_user.setText(p.ssh_user or "oracle")
        self.ssh_auth.setCurrentIndex(1 if p.ssh_auth == "key" else 0)
        self.key_row.setVisible(p.ssh_auth == "key")
        self.ssh_key.setText(p.ssh_key_path)
        self.ssh_pw.clear()
        self.export_dir.setText(p.export_log_dir)
        self.test_result.hide()

    def _profile_from_form(self) -> Profile:
        return Profile(
            name=self.name.text().strip(), env=self.env.currentText(), host=self.host.text().strip(),
            port=self.port.value(), service=self.service.text().strip(), user=self.user.text().strip(),
            protocol="tcps" if self.tcps.isChecked() else "tcp", customer=self.customer.text().strip(),
            ssh_enabled=self.ssh_on.isChecked(), ssh_host=self.ssh_host.text().strip(), ssh_port=self.ssh_port.value(),
            ssh_user=self.ssh_user.text().strip(), ssh_auth="key" if self.ssh_auth.currentIndex() == 1 else "password",
            ssh_key_path=self.ssh_key.text().strip(), export_log_dir=self.export_dir.text().strip())

    def _validate(self, p):
        missing = [n for n, v in [("프로필 이름", p.name), ("호스트", p.host), ("서비스 이름", p.service), ("점검용 계정", p.user)] if not v]
        if p.name and (p.name == "DEMO" or any(c in p.name for c in "/\\:*?\"<>|")):
            return "프로필 이름에 DEMO 나 / \\ : * ? \" < > | 는 쓸 수 없습니다."
        return ("다음 칸을 채워 주세요: " + ", ".join(missing)) if missing else ""

    def _save(self, go):
        p = self._profile_from_form()
        err = self._validate(p)
        if err:
            QMessageBox.warning(self, "입력 확인", err)
            return
        where = []
        for key, box in ((f"{p.name}/db", self.pw), (f"{p.name}/ssh", self.ssh_pw)):
            if box.text():
                where.append(self.store.set_secret(key, box.text()))
                box.clear()
        self.store.put(p)
        self.load(p)
        self._render_profiles()
        self.profiles_changed.emit()
        if "memory" in where:
            QMessageBox.information(self, "저장", "접속 정보를 저장했습니다.\n자격 증명 관리자를 쓸 수 없어 패스워드는 프로그램을 끌 때까지만 기억합니다.")
        if go:
            self.open_check.emit(p.name)

    def _test(self):
        p = self._profile_from_form()
        err = self._validate(p)
        if err:
            QMessageBox.warning(self, "입력 확인", err)
            return
        db_pw = self.pw.text() or self.store.get_secret(f"{p.name}/db")
        ssh_pw = self.ssh_pw.text() or self.store.get_secret(f"{p.name}/ssh")
        if not db_pw:
            QMessageBox.warning(self, "패스워드", "DB 패스워드를 입력하세요.")
            return
        self.test_btn.setEnabled(False)
        self.test_btn.setText("확인 중…")
        self._thread = QThread(self)
        self._worker = TestWorker(p, db_pw, ssh_pw)
        self._worker.moveToThread(self._thread)
        self._thread.started.connect(self._worker.run)
        self._worker.done.connect(self._tested)
        self._worker.done.connect(self._thread.quit)
        self._thread.start()

    def _tested(self, out):
        self._client_mode_changed()
        self.test_btn.setEnabled(True)
        self.test_btn.setText("연결 테스트")
        ok = all(o for o, _ in out)
        self.test_result.setText("<br>".join(("✔ " if o else "✖ ") + m for o, m in out))
        bg, fg = ("#DDF5E3", "#14632C") if ok else ("#FDECEA", "#7A1A12")
        self.test_result.setStyleSheet(f"background:{bg}; color:{fg}; border-radius:6px; padding:10px; font-weight:700;")
        self.test_result.show()

    def _render_profiles(self):
        lay = self.profiles_lay
        while lay.count():
            it = lay.takeAt(0)
            if it.widget():
                it.widget().deleteLater()
        lay.addWidget(label(f"등록된 접속 {len(self.store.profiles)}개", "CardTitle"))
        lay.addWidget(label("누르면 왼쪽에서 수정할 수 있습니다. DEMO 는 예시 데이터로 화면과 보고서를 체험하는 접속입니다.", "Small", wrap=True))
        for p in self.store.profiles:
            box = ClickFrame()
            box.setObjectName("Profile")
            box.setStyleSheet(f"#Profile {{ border:1px solid {theme.BORDER}; border-radius:8px; background:white; }}"
                              f"#Profile:hover {{ border-color:{theme.ACCENT}; }}")
            bl = QVBoxLayout(box)
            bl.setContentsMargins(12, 10, 12, 10)
            bl.setSpacing(4)
            top = QHBoxLayout()
            top.addWidget(label(f"<b>{p.name}</b>"))
            fg, bg = ENV_CHIP.get(p.env, ENV_CHIP["운영"])
            top.addWidget(chip(p.env, fg, bg))
            if p.ssh_enabled:
                top.addWidget(chip("SSH", "#6B3FA0", "#F1E9FB"))
            if p.protocol == "tcps":
                top.addWidget(chip("TCPS", theme.ACCENT, theme.ACCENT_SOFT))
            top.addStretch()
            bl.addLayout(top)
            bl.addWidget(label(f"{p.user} @ {p.host}:{p.port}/{p.service}", "Mono"))
            if p.ssh_enabled:
                bl.addWidget(label(f"SSH {p.ssh_user} @ {p.ssh_target}:{p.ssh_port}", "Small"))
            if not p.demo:
                box.setCursor(Qt.PointingHandCursor)
                box.clicked.connect(lambda _=False, p=p: self.load(p))
            lay.addWidget(box)

    def _account_help(self):
        f, lay = card()
        lay.addWidget(label("점검용 계정이 아직 없나요?", "CardTitle"))
        lay.addWidget(label(f"DBA 계정으로 한 번만 접속하면 OraCheck 가 조회 전용 점검 계정(ORAMON)을 만들고 필요한 권한 "
                            f"{len(catalog.REQUIRED_OBJECTS) + 1}개만 줍니다. 데이터를 바꾸는 권한은 주지 않습니다. (다음 단계에서 연결)",
                            "Muted", wrap=True))
        b = QPushButton("점검 계정 만들기…")
        b.clicked.connect(lambda: AccountWizard(self.host.text(), self.port.value(), self.service.text(), self).exec())
        lay.addWidget(b, 0, Qt.AlignLeft)
        return f


class AccountWizard(QDialog):
    """DBA 계정으로 접속 → 새 계정 정보 → 권한 검토 → 실행 결과 (4단계)."""

    TITLES = ["DBA 로 접속", "새 계정 정보", "권한 확인", "완료"]

    def __init__(self, host, port, service, parent=None):
        super().__init__(parent)
        self.setWindowTitle("점검 계정 만들기")
        self.setMinimumSize(720, 620)
        self.setStyleSheet(f"QDialog {{ background:{theme.BG}; }}")
        root = QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 20)
        root.setSpacing(14)
        root.addWidget(label("점검 계정 만들기", "PageTitle"))
        self.step_row = QHBoxLayout()
        self.step_labels = []
        for i, t in enumerate(self.TITLES):
            s = label(f"{i + 1}. {t}")
            self.step_labels.append(s)
            self.step_row.addWidget(s)
        self.step_row.addStretch()
        root.addLayout(self.step_row)

        self.stack = QStackedWidget()
        root.addWidget(self.stack, 1)
        self.stack.addWidget(self._dba(host, port, service))
        self.stack.addWidget(self._newuser())
        self.stack.addWidget(self._grants())
        self.stack.addWidget(self._done())

        nav = QHBoxLayout()
        self.back = QPushButton("이전")
        self.back.clicked.connect(lambda: self._go(self.stack.currentIndex() - 1))
        self.cancel = QPushButton("취소")
        self.cancel.clicked.connect(self.reject)
        self.next = QPushButton("다음")
        self.next.setObjectName("Primary")
        self.next.clicked.connect(self._next)
        nav.addWidget(self.cancel)
        nav.addStretch()
        nav.addWidget(self.back)
        nav.addWidget(self.next)
        root.addLayout(nav)
        self._go(0)

    def _go(self, i):
        i = max(0, min(3, i))
        self.stack.setCurrentIndex(i)
        for n, s in enumerate(self.step_labels):
            cur = n == i
            s.setStyleSheet(
                f"padding:6px 12px; border-radius:14px; font-weight:{700 if cur else 400};"
                f"background:{theme.ACCENT if cur else '#E6EAF0'}; color:{'white' if cur else theme.MUTED};")
        self.back.setVisible(0 < i < 3)
        self.cancel.setVisible(i < 3)
        self.next.setText({2: "계정 만들기", 3: "닫기"}.get(i, "다음"))
        if i == 2:
            self.preview.setPlainText(catalog.grant_preview(self.new_user.text().strip().upper() or "ORAMON"))

    def _next(self):
        i = self.stack.currentIndex()
        if i == 1 and self.new_pw.text() != self.new_pw2.text():
            QMessageBox.warning(self, "패스워드 확인", "두 패스워드가 다릅니다. 다시 입력하세요.")
            return
        if i == 2:
            ans = QMessageBox.question(
                self, "계정을 만들까요?",
                f"{self.new_user.text().upper()} 계정을 만들고 조회 권한 {len(catalog.REQUIRED_OBJECTS) + 1}개를 줍니다.\n이 작업은 DB 에 계정을 추가합니다. 계속할까요?")
            if ans != QMessageBox.Yes:
                return
            for w in (self.dba_pw, self.new_pw, self.new_pw2):
                w.clear()
        if i == 3:
            self.accept()
            return
        self._go(i + 1)

    def _page(self, title, sub):
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(0, 0, 0, 0)
        f, lay = card((22, 18, 22, 18), 10)
        lay.addWidget(label(title, "CardTitle"))
        lay.addWidget(label(sub, "Muted", wrap=True))
        v.addWidget(f)
        v.addStretch()
        return w, lay

    def _dba(self, host, port, service):
        w, lay = self._page("DBA 계정으로 접속합니다",
                            "계정을 만들 때 한 번만 씁니다. DBA 패스워드는 저장하지 않고, 계정을 만든 뒤 바로 메모리에서 지웁니다.")
        form = QFormLayout()
        form.setVerticalSpacing(10)
        form.addRow(label("대상 DB"), label(f"{host}:{port}/{service}", "Mono"))
        self.dba_user = QLineEdit("SYSTEM")
        field(form, "DBA 계정", self.dba_user, "CREATE USER, GRANT 권한이 있는 계정")
        self.dba_pw = password_box()
        field(form, "DBA 패스워드", self.dba_pw)
        lay.addLayout(form)
        return w

    def _newuser(self):
        w, lay = self._page("새 점검 계정 정보", "OraCheck 가 앞으로 점검할 때 쓸 계정입니다.")
        form = QFormLayout()
        form.setVerticalSpacing(10)
        self.new_user = QLineEdit("ORAMON")
        field(form, "계정 이름", self.new_user, "영문으로 시작, 30자 이내")
        self.new_pw = password_box("새 패스워드")
        field(form, "패스워드", self.new_pw, "DB 패스워드 정책을 따릅니다.")
        self.new_pw2 = password_box("한 번 더 입력")
        field(form, "패스워드 확인", self.new_pw2)
        self.save_profile = QCheckBox("만든 계정으로 이 접속을 바로 등록")
        self.save_profile.setChecked(True)
        lay.addLayout(form)
        lay.addWidget(self.save_profile)
        return w

    def _grants(self):
        w, lay = self._page("이 권한만 줍니다",
                            f"접속 권한(CREATE SESSION)과 점검에 필요한 딕셔너리 뷰 {len(catalog.REQUIRED_OBJECTS)}개의 조회(SELECT) 권한뿐입니다. "
                            "테이블 데이터를 읽거나 바꾸는 권한, DDL 권한은 주지 않습니다.")
        grid = QGridLayout()
        grid.setHorizontalSpacing(18)
        grid.setVerticalSpacing(4)
        items = ["CREATE SESSION (접속)"] + [f"SELECT  {o}" for o in catalog.REQUIRED_OBJECTS]
        for i, t in enumerate(items):
            grid.addWidget(label("✔  " + t, "Small"), i // 2, i % 2)
        lay.addLayout(grid)
        lay.addWidget(label("실행할 SQL 미리보기 (패스워드는 표시하지 않음)", "Small"))
        self.preview = QPlainTextEdit()
        self.preview.setObjectName("Code")
        self.preview.setReadOnly(True)
        self.preview.setMinimumHeight(150)
        lay.addWidget(self.preview)
        return w

    def _done(self):
        w, lay = self._page("계정을 만들었습니다 (시안)",
                            f"ORAMON 계정 생성과 권한 {len(catalog.REQUIRED_OBJECTS) + 1}개 부여를 마쳤습니다.")
        lay.addWidget(label("DBA 패스워드는 저장하지 않았고 메모리에서 지웠습니다. 점검 계정 패스워드는 Windows 자격 증명 관리자에 암호화해 보관했습니다.",
                            wrap=True))
        return w
