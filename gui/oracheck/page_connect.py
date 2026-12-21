"""접속 관리: 기존 계정으로 접속 등록 + 점검 계정 만들기 마법사."""
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QButtonGroup, QDialog, QFormLayout, QFrame, QGridLayout, QHBoxLayout, QLineEdit, QMessageBox,
    QPlainTextEdit, QPushButton, QRadioButton, QScrollArea, QSpinBox, QStackedWidget, QVBoxLayout, QWidget,
    QComboBox, QCheckBox,
)

from . import sample_data as sd, theme
from .widgets import card, chip, label, page_header

ENV_CHIP = {"운영": ("#FFFFFF", "#B42318"), "검증": ("#6B4400", "#FFE8A3"), "개발": ("#14632C", "#DDF5E3")}


def field(form: QFormLayout, title: str, w: QWidget, help_text: str = ""):
    box = QWidget()
    v = QVBoxLayout(box)
    v.setContentsMargins(0, 0, 0, 0)
    v.setSpacing(3)
    v.addWidget(w)
    if help_text:
        v.addWidget(label(help_text, "Small", wrap=True))
    form.addRow(label(title), box)


def password_box(placeholder="입력해도 화면에 표시되지 않습니다") -> QLineEdit:
    e = QLineEdit()
    e.setEchoMode(QLineEdit.Password)
    e.setPlaceholderText(placeholder)
    # 패스워드 입력란은 복사·끌어내기를 막는다.
    e.setContextMenuPolicy(Qt.NoContextMenu)
    e.setDragEnabled(False)
    return e


class ConnectPage(QWidget):
    open_check = Signal(str)

    def __init__(self):
        super().__init__()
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
            "점검할 Oracle DB 를 한 번 등록하면, 다음부터는 실행하고 \"지금 점검\" 만 누르면 됩니다."))
        root.addLayout(self._steps())

        body = QHBoxLayout()
        body.setSpacing(18)
        body.addWidget(self._form(), 3)
        right = QVBoxLayout()
        right.setSpacing(18)
        right.addWidget(self._profiles())
        right.addWidget(self._account_help())
        right.addStretch()
        body.addLayout(right, 2)
        root.addLayout(body)
        root.addStretch()

    # 1-2-3 단계 안내
    def _steps(self):
        row = QHBoxLayout()
        row.setSpacing(12)
        steps = [("1", "접속 등록", "DB 주소와 점검용 계정을 입력하고 연결을 확인합니다.", True),
                 ("2", "점검", "\"지금 점검\" 을 누르면 12개 항목을 몇 초 안에 조회합니다.", False),
                 ("3", "결과 확인", "정상·경고·위험을 한눈에 보고, 할 일을 따라 조치합니다.", False)]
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
            top.addWidget(label(t + ("  · 지금 단계" if cur else ""), "CardTitle"))
            top.addStretch()
            lay.addLayout(top)
            lay.addWidget(label(d, "Muted", wrap=True))
            row.addWidget(f, 1)
        return row

    def _form(self):
        f, lay = card((22, 18, 22, 20), 12)
        lay.addWidget(label("새 접속 등록", "CardTitle"))

        mode = QHBoxLayout()
        mode.setSpacing(0)
        self.mode_group = QButtonGroup(self)
        for i, t in enumerate(["기존 계정 사용", "점검 계정 새로 만들기"]):
            b = QPushButton(t)
            b.setObjectName("Seg")
            b.setCheckable(True)
            b.setChecked(i == 0)
            self.mode_group.addButton(b, i)
            mode.addWidget(b)
        mode.addStretch()
        lay.addLayout(mode)
        self.mode_group.idClicked.connect(self._mode_changed)
        self.mode_hint = label("이미 있는 점검용 계정(예: ORAMON)의 정보를 입력하세요. 모르는 값은 DBA 에게 \"호스트, 포트, 서비스 이름\" 을 물어보세요.",
                               "Muted", wrap=True)
        lay.addWidget(self.mode_hint)

        form = QFormLayout()
        form.setLabelAlignment(Qt.AlignRight | Qt.AlignVCenter)
        form.setHorizontalSpacing(14)
        form.setVerticalSpacing(10)
        self.name = QLineEdit("PRODDB")
        field(form, "프로필 이름", self.name, "화면에 보일 이름입니다.")
        self.env = QComboBox()
        self.env.addItems(["운영", "검증", "개발"])
        field(form, "구분", self.env, "운영 DB 는 암호화 연결을 꼭 켜세요.")
        hp = QHBoxLayout()
        self.host = QLineEdit("dbsrv01.corp.local")
        self.port = QSpinBox()
        self.port.setRange(1, 65535)
        self.port.setValue(1521)
        self.port.setFixedWidth(100)
        hp.addWidget(self.host, 1)
        hp.addWidget(label("포트"))
        hp.addWidget(self.port)
        hpw = QWidget()
        hpw.setLayout(hp)
        hp.setContentsMargins(0, 0, 0, 0)
        field(form, "호스트", hpw, "서버 이름 또는 IP · 포트는 보통 1521 (TCPS 는 2484)")
        self.service = QLineEdit("PRODDB")
        field(form, "서비스 이름", self.service, "SERVICE_NAME (SID 아님)")
        self.user = QLineEdit("ORAMON")
        field(form, "점검용 계정", self.user, "조회 권한만 있는 전용 계정을 권장합니다. SYS·SYSTEM 은 쓰지 마세요.")
        self.pw = password_box()
        field(form, "패스워드", self.pw)
        lay.addLayout(form)

        note = QFrame()
        note.setObjectName("Note")
        note.setStyleSheet(f"#Note {{ background:{theme.ACCENT_SOFT}; border-radius:8px; }}")
        nl = QVBoxLayout(note)
        nl.setContentsMargins(14, 10, 14, 10)
        nl.addWidget(label("<b>패스워드는 어디에도 글자로 남지 않습니다.</b> 화면·설정 파일·로그·리포트에 쓰지 않고, "
                           "Windows 자격 증명 관리자에 암호화해 보관합니다. 이 PC 의 내 Windows 계정에서만 꺼낼 수 있습니다.",
                           wrap=True))
        lay.addWidget(note)

        lay.addWidget(label("전송 구간 암호화", "CardTitle"))
        self.enc = QButtonGroup(self)
        for i, (t, d) in enumerate([
                ("TCPS (TLS) 암호화  · 권장", "서버 인증서를 확인해 가짜 서버 접속을 막습니다."),
                ("Oracle 네이티브 네트워크 암호화 (NNE)", "DB 서버에 NNE 가 설정되어 있어야 합니다."),
                ("암호화 안 함  · 경고", "점검 결과가 네트워크에 평문으로 오갑니다. 사내 개발 DB 에만 쓰세요.")]):
            rb = QRadioButton(t)
            rb.setChecked(i == 0)
            self.enc.addButton(rb, i)
            lay.addWidget(rb)
            lay.addWidget(label("      " + d, "Small", wrap=True))

        self.test_result = label("", wrap=True)
        self.test_result.hide()
        lay.addWidget(self.test_result)

        btns = QHBoxLayout()
        test = QPushButton("연결 테스트")
        test.clicked.connect(self._test)
        save = QPushButton("저장하고 점검 시작")
        save.setObjectName("Primary")
        save.clicked.connect(self._save)
        btns.addWidget(test)
        btns.addWidget(save)
        btns.addStretch()
        lay.addLayout(btns)
        return f

    def _mode_changed(self, idx):
        if idx == 1:
            self.mode_group.button(0).setChecked(True)
            AccountWizard(self.host.text(), self.port.value(), self.service.text(), self).exec()

    def _test(self):
        # 외관 단계: 실제 접속 대신 예시 결과를 보여준다.
        self.test_result.setText(
            "✔  연결 성공 · Oracle 19.21 · TCPS 암호화 · 점검 권한 15/15 확인 (예시 결과)")
        self.test_result.setStyleSheet("background:#DDF5E3; color:#14632C; border-radius:6px; padding:10px; font-weight:700;")
        self.test_result.show()

    def _save(self):
        self.pw.clear()
        QMessageBox.information(self, "저장 완료 (예시)",
                                f"'{self.name.text()}' 접속을 저장했습니다.\n패스워드는 Windows 자격 증명 관리자에 암호화해 보관했습니다.\n\n일일점검 화면으로 이동합니다.")
        self.open_check.emit(self.name.text())

    def _profiles(self):
        f, lay = card()
        lay.addWidget(label(f"등록된 접속 {len(sd.PROFILES)}개", "CardTitle"))
        for p in sd.PROFILES:
            box = QFrame()
            box.setObjectName("Profile")
            box.setStyleSheet(f"#Profile {{ border:1px solid {theme.BORDER}; border-radius:8px; }}")
            bl = QVBoxLayout(box)
            bl.setContentsMargins(12, 10, 12, 10)
            bl.setSpacing(4)
            top = QHBoxLayout()
            top.addWidget(label(f"<b>{p['name']}</b>"))
            fg, bg = ENV_CHIP[p["env"]]
            top.addWidget(chip(p["env"], fg, bg))
            if p["enc"] == "없음":
                top.addWidget(chip("암호화 안 됨", "#6B4400", "#FFE8A3"))
            else:
                top.addWidget(chip(p["enc"] + " 암호화", theme.ACCENT, theme.ACCENT_SOFT))
            top.addStretch()
            bl.addLayout(top)
            bl.addWidget(label(f"{p['user']} @ {p['host']}:{p['port']}/{p['service']}", "Mono"))
            bl.addWidget(label(f"마지막 점검 {p['last']} · {p['state']}", "Small"))
            lay.addWidget(box)
        return f

    def _account_help(self):
        f, lay = card()
        lay.addWidget(label("점검용 계정이 아직 없나요?", "CardTitle"))
        lay.addWidget(label("DBA 계정으로 한 번만 접속하면 OraCheck 가 조회 전용 점검 계정(ORAMON)을 만들고 필요한 권한 15개만 줍니다. "
                            "데이터를 바꾸는 권한은 주지 않습니다.", "Muted", wrap=True))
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
            self.preview.setPlainText(sd.grant_preview(self.new_user.text().strip().upper() or "ORAMON"))

    def _next(self):
        i = self.stack.currentIndex()
        if i == 1 and self.new_pw.text() != self.new_pw2.text():
            QMessageBox.warning(self, "패스워드 확인", "두 패스워드가 다릅니다. 다시 입력하세요.")
            return
        if i == 2:
            ans = QMessageBox.question(
                self, "계정을 만들까요?",
                f"{self.new_user.text().upper()} 계정을 만들고 조회 권한 15개를 줍니다.\n이 작업은 DB 에 계정을 추가합니다. 계속할까요?")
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
                            "접속 권한(CREATE SESSION)과 점검에 필요한 딕셔너리 뷰 14개의 조회(SELECT) 권한뿐입니다. "
                            "테이블 데이터를 읽거나 바꾸는 권한, DDL 권한은 주지 않습니다.")
        grid = QGridLayout()
        grid.setHorizontalSpacing(18)
        grid.setVerticalSpacing(4)
        items = ["CREATE SESSION (접속)"] + [f"SELECT  {o}" for o in sd.REQUIRED_OBJECTS]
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
        w, lay = self._page("계정을 만들었습니다 (예시)",
                            "ORAMON 계정 생성과 권한 15개 부여를 마쳤습니다. 연결 테스트로 권한 15/15 를 확인했습니다.")
        lay.addWidget(label("DBA 패스워드는 저장하지 않았고 메모리에서 지웠습니다. 점검 계정 패스워드는 Windows 자격 증명 관리자에 암호화해 보관했습니다.",
                            wrap=True))
        return w
