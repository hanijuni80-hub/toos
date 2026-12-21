"""점검 실행. 선택한 항목을 순서대로 돌려 결과(표 + 판정)를 만든다.

DB 는 python-oracledb thin 모드(Oracle Client 불필요), 서버 명령은 paramiko SSH 로 실행한다.
SSH 로 실행하는 명령도 아래 상수뿐이며 사용자 입력은 shlex 로 감싼 경로 하나(Export 로그 폴더)만 들어간다.
"""
import datetime as dt
import platform
import shlex
import socket
import subprocess
import sys
from dataclasses import dataclass, field

from . import catalog
from .catalog import BY_ID, CheckItem
from .profiles import Profile

NORMAL, ABNORMAL, SKIPPED, ERROR = "Normal", "Abnormal", "Skipped", "Error"


@dataclass
class Result:
    id: str
    status: str
    summary: str
    columns: tuple = ()
    rows: list = field(default_factory=list)
    auto_status: str = ""   # 자동 판정 (사용자가 바꾸기 전 값)

    def __post_init__(self):
        self.auto_status = self.auto_status or self.status


@dataclass
class Report:
    profile: Profile
    started: dt.datetime
    instance: list = field(default_factory=list)   # 보고서 2장 행들
    results: list = field(default_factory=list)    # Result, 선택 순서대로


SQL_INSTANCE = (
    "SELECT d.name, i.inst_id, i.instance_name, i.host_name, i.version,\n"
    "       TO_CHAR(i.startup_time, 'YYYY/MM/DD HH24:MI:SS'), DECODE(i.parallel, 'YES', 'YES', 'NO'), d.log_mode\n"
    "  FROM gv$instance i CROSS JOIN v$database d ORDER BY i.inst_id")

SSH_LISTENER_PS = "ps -ef | grep '[t]nslsnr'"
SSH_LISTENER_STATUS = "bash -lc 'lsnrctl status' 2>&1 | tail -n 40"
SSH_DF = "df -Pm"


class Context:
    """DB·SSH 연결을 필요할 때 한 번만 연다."""

    def __init__(self, profile: Profile, db_password: str, ssh_password: str):
        self.p = profile
        self._dbpw = db_password
        self._sshpw = ssh_password
        self._conn = None
        self._conn_error = None
        self._ssh = None
        self._ssh_error = None

    def db(self):
        if self._conn is None and self._conn_error is None:
            try:
                import oracledb
                from . import oraclient
                oraclient.ensure_mode()
                self._conn = oracledb.connect(user=self.p.user, password=self._dbpw, host=self.p.host, port=self.p.port,
                                              service_name=self.p.service, protocol=self.p.protocol or "tcp",
                                              tcp_connect_timeout=10)
            except Exception as e:  # 패스워드가 오류 문구에 들어가지 않도록 메시지만 정리
                msg = _clean(str(e), self._dbpw)
                if "DPY-3010" in msg:
                    msg = ("이 DB 버전(12.1 미만, 예: 11g)은 Oracle Client 가 필요합니다. PC 에 Oracle Client 를 설치하고 "
                           "PATH 에 등록한 뒤 OraCheck 를 다시 시작하세요. (" + msg[:120] + ")")
                self._conn_error = msg
            finally:
                self._dbpw = ""
        if self._conn is None:
            raise RuntimeError(self._conn_error)
        return self._conn

    def query(self, sql: str):
        cur = self.db().cursor()
        try:
            cur.execute(sql)
            return cur.fetchall()
        finally:
            cur.close()

    def ssh(self, command: str) -> str:
        if not self.p.ssh_enabled:
            raise RuntimeError("SSH 접속 정보가 없습니다 (접속 관리에서 입력)")
        if self._ssh is None and self._ssh_error is None:
            try:
                import paramiko
                c = paramiko.SSHClient()
                c.load_system_host_keys()
                c.set_missing_host_key_policy(paramiko.WarningPolicy())
                kw = dict(hostname=self.p.ssh_target, port=self.p.ssh_port, username=self.p.ssh_user, timeout=10,
                          allow_agent=False, look_for_keys=False)
                if self.p.ssh_auth == "key":
                    kw["key_filename"] = self.p.ssh_key_path
                    if self._sshpw:
                        kw["passphrase"] = self._sshpw
                else:
                    kw["password"] = self._sshpw
                c.connect(**kw)
                self._ssh = c
            except Exception as e:
                self._ssh_error = _clean(f"SSH 접속 실패: {e}", self._sshpw)
            finally:
                self._sshpw = ""
        if self._ssh is None:
            raise RuntimeError(self._ssh_error)
        _, out, err = self._ssh.exec_command(command, timeout=30)
        return out.read().decode("utf-8", "replace") + err.read().decode("utf-8", "replace")

    def close(self):
        for c in (self._conn, self._ssh):
            try:
                c and c.close()
            except Exception:
                pass


def _clean(msg: str, secret: str) -> str:
    return msg.replace(secret, "****") if secret else msg


def _num(v):
    return float(v or 0)


def _fmt(n, digits=0):
    return f"{n:,.{digits}f}"


# ── 항목별 실행 ──────────────────────────────────────────────────────────
def run_item(item: CheckItem, ctx: Context) -> Result:
    fn = globals().get("chk_" + item.id)
    try:
        return fn(item, ctx) if fn else _generic(item, ctx)
    except Exception as e:
        return Result(item.id, ERROR, " ".join(str(e).split())[:300])


def _generic(item, ctx):
    rows = [[_cell(v) for v in r] for r in ctx.query(item.sql)]
    return Result(item.id, NORMAL, f"{len(rows)}건", item.columns, rows)


def _cell(v):
    if isinstance(v, float):
        return _fmt(v) if v.is_integer() else f"{v:,.2f}"
    if isinstance(v, int):
        return _fmt(v)
    return "" if v is None else str(v)


def chk_listener_process(item, ctx):
    out = ctx.ssh(SSH_LISTENER_PS).strip()
    lines = [l for l in out.splitlines() if "tnslsnr" in l]
    if lines:
        return Result(item.id, NORMAL, f"tnslsnr 프로세스 {len(lines)}개", ("PROCESS",), [[l[:150]] for l in lines])
    return Result(item.id, ABNORMAL, "tnslsnr 프로세스 없음")


def chk_listener_status(item, ctx):
    out = ctx.ssh(SSH_LISTENER_STATUS)
    ok = "completed successfully" in out or "성공적으로" in out
    rows = [[l] for l in out.splitlines() if l.strip()][-20:]
    return Result(item.id, NORMAL if ok else ABNORMAL,
                  "lsnrctl status 정상" if ok else "lsnrctl status 실패 또는 응답 없음", ("OUTPUT",), rows)


def chk_tns_ping(item, ctx):
    t0 = dt.datetime.now()
    try:
        with socket.create_connection((ctx.p.host, ctx.p.port), timeout=5):
            pass
    except OSError as e:
        return Result(item.id, ABNORMAL, f"{ctx.p.host}:{ctx.p.port} 응답 없음 ({e.__class__.__name__})")
    ms = (dt.datetime.now() - t0).total_seconds() * 1000
    return Result(item.id, NORMAL, f"{ctx.p.host}:{ctx.p.port} 응답 {ms:.0f}ms")


def chk_server_network(item, ctx):
    win = platform.system() == "Windows"
    args = ["ping", "-n" if win else "-c", "3", ctx.p.host]
    flags = 0x08000000 if win else 0  # CREATE_NO_WINDOW: 검은 창이 뜨지 않게
    try:
        r = subprocess.run(args, capture_output=True, timeout=20, creationflags=flags)
        out = r.stdout.decode("cp949" if win else "utf-8", "replace")
    except (OSError, subprocess.TimeoutExpired) as e:
        return Result(item.id, ERROR, f"ping 실행 실패: {e}")
    ok = r.returncode == 0
    last = [l.strip() for l in out.splitlines() if l.strip()][-2:]
    return Result(item.id, NORMAL if ok else ABNORMAL, " / ".join(last) or ("응답 있음" if ok else "응답 없음"))


def chk_db_connection(item, ctx):
    v = ctx.query("SELECT banner FROM v$version WHERE ROWNUM = 1")
    return Result(item.id, NORMAL, f"접속 성공 · {v[0][0] if v else ''}")


def _ts_rows(ctx):
    rows = []
    for name, total, mx, used, free in ctx.query(BY_ID["tablespace_usage"].sql):
        total, mx, used, free = map(_num, (total, mx, used, free))
        max_free = mx - used
        ratio = used / total * 100 if total else 0
        max_rt = used / mx * 100 if mx else 0
        rows.append((name, total, mx, used, free, max_free, ratio, max_rt))
    return rows


def _ts_table(rows):
    return [[n, _fmt(t), _fmt(m), _fmt(u), _fmt(f), _fmt(mf), f"{r:.1f}", f"{mr:.1f}"] for n, t, m, u, f, mf, r, mr in rows]


def chk_tablespace_check(item, ctx):
    rows = _ts_rows(ctx)
    bad = [r for r in rows if r[7] >= catalog.TS_ABNORMAL_PCT and not r[0].startswith(("TEMP", "UNDO"))]
    if bad:
        return Result(item.id, ABNORMAL, f"MAX_RT {catalog.TS_ABNORMAL_PCT:.0f}% 이상 {len(bad)}개: "
                      + ", ".join(f"{r[0]} {r[7]:.1f}%" for r in bad[:5]), BY_ID["tablespace_usage"].columns, _ts_table(bad))
    perm = [r for r in rows if not r[0].startswith(("TEMP", "UNDO"))]
    top = max(perm, key=lambda r: r[7]) if perm else None
    return Result(item.id, NORMAL, f"{len(rows)}개 모두 {catalog.TS_ABNORMAL_PCT:.0f}% 미만"
                  + (f" (최고 {top[0]} {top[7]:.1f}%)" if top else ""))


def chk_tablespace_usage(item, ctx):
    rows = _ts_rows(ctx)
    return Result(item.id, NORMAL, f"{len(rows)}개", item.columns, _ts_table(rows))


def chk_alert_log(item, ctx):
    rows = [[_cell(v) for v in r] for r in ctx.query(item.sql)]
    if not rows:
        return Result(item.id, NORMAL, "최근 24시간 ORA- 오류 없음")
    return Result(item.id, ABNORMAL, f"최근 24시간 ORA- 메시지 {len(rows)}건", item.columns, rows[:50])


def chk_export_backup(item, ctx):
    d = ctx.p.export_log_dir.strip()
    if not d:
        return Result(item.id, SKIPPED, "Export 로그 폴더가 지정되지 않음 (접속 관리 > SSH 에서 입력)")
    q = shlex.quote(d.rstrip("/"))
    out = ctx.ssh(f"f=$(ls -t {q}/*.log 2>/dev/null | head -1); [ -n \"$f\" ] && "
                  f"{{ echo \"$f\"; stat -c %Y \"$f\"; tail -n 5 \"$f\"; }}")
    lines = out.splitlines()
    if len(lines) < 2 or not lines[1].strip().isdigit():
        return Result(item.id, ABNORMAL, f"{d} 에서 로그 파일을 찾지 못함")
    path, mtime, tail = lines[0], dt.datetime.fromtimestamp(int(lines[1])), lines[2:]
    age_h = (dt.datetime.now() - mtime).total_seconds() / 3600
    text = "\n".join(tail)
    ok_end = "successfully completed" in text or "성공적으로 완료" in text
    has_err = "ORA-" in text or "error" in text.lower()
    ok = ok_end and age_h < catalog.EXPORT_MAX_AGE_H
    why = [] if ok else (["완료 문구 없음"] if not ok_end else []) + (["오류 포함"] if has_err else []) + \
        ([f"{age_h:.0f}시간 지남"] if age_h >= catalog.EXPORT_MAX_AGE_H else [])
    return Result(item.id, NORMAL if ok else ABNORMAL,
                  f"{path} ({mtime:%Y-%m-%d %H:%M})" + ("" if ok else " · " + ", ".join(why)),
                  ("LAST LINES",), [[l] for l in tail])


def _df_rows(ctx):
    rows = []
    for line in ctx.ssh(SSH_DF).splitlines()[1:]:
        parts = line.split()
        if len(parts) < 6 or not parts[1].isdigit():
            continue
        size, used, avail = int(parts[1]), int(parts[2]), int(parts[3])
        pct = float(parts[4].rstrip("%") or 0)
        rows.append((parts[5], size, used, avail, pct))
    return rows


def _df_table(rows):
    return [[m, _fmt(s), _fmt(u), _fmt(a), f"{p:.1f}"] for m, s, u, a, p in rows]


def chk_filesystem_check(item, ctx):
    rows = _df_rows(ctx)
    bad = [r for r in rows if r[4] >= catalog.FS_ABNORMAL_PCT]
    if bad:
        return Result(item.id, ABNORMAL, f"사용률 {catalog.FS_ABNORMAL_PCT:.0f}% 이상 {len(bad)}개: "
                      + ", ".join(f"{r[0]} {r[4]:.0f}%" for r in bad[:5]), BY_ID["filesystem_usage"].columns, _df_table(bad))
    return Result(item.id, NORMAL, f"{len(rows)}개 모두 {catalog.FS_ABNORMAL_PCT:.0f}% 미만")


def chk_filesystem_usage(item, ctx):
    rows = _df_rows(ctx)
    return Result(item.id, NORMAL, f"{len(rows)}개", item.columns, _df_table(rows))


def chk_buffer_cache(item, ctx):
    rows = []
    for t, inst, lr, pr, prd, prdl in ctx.query(item.sql):
        lr, pr, prd, prdl = map(_num, (lr, pr, prd, prdl))
        ratio = (1 - (pr - prd - prdl) / lr) * 100 if lr else 0
        rows.append([t, _cell(inst), _fmt(lr), _fmt(pr), _fmt(prd), _fmt(prdl), f"{ratio:.2f}%"])
    return Result(item.id, NORMAL, " · ".join(f"INST {r[1]}: {r[6]}" for r in rows), item.columns, rows)


def chk_memory_sort(item, ctx):
    rows = []
    for inst, mem, disk in ctx.query(item.sql):
        mem, disk = _num(mem), _num(disk)
        ratio = mem / (mem + disk) * 100 if mem + disk else 100
        rows.append([_cell(inst), _fmt(mem), _fmt(disk), f"{ratio:.0f}%" if ratio >= 99.995 else f"{ratio:.2f}%"])
    return Result(item.id, NORMAL, " · ".join(f"INST {r[0]}: {r[3]}" for r in rows), item.columns, rows)


def chk_parsing_rate(item, ctx):
    rows = []
    for inst, total, hard, execs in ctx.query(item.sql):
        total, hard, execs = map(_num, (total, hard, execs))
        if not execs:
            rows.append([_cell(inst), "-", "-", "-"])
            continue
        rows.append([_cell(inst), f"{(total - hard) / execs * 100:.3f}", f"{hard / execs * 100:.3f}",
                     f"{(execs - total) / execs * 100:.3f}"])
    return Result(item.id, NORMAL, " · ".join(f"INST {r[0]}: Hard {r[2]}%" for r in rows), item.columns, rows)


def chk_library_cache(item, ctx):
    r = _generic(item, ctx)
    r.summary = " · ".join(f"INST {x[1]}: {x[2]}" for x in r.rows)
    return r


chk_dictionary_cache = chk_library_cache


def chk_session_count(item, ctx):
    r = _generic(item, ctx)
    r.summary = " · ".join(f"INST {x[1]}: 전체 {x[2]}, 활성 {x[3]}" for x in r.rows)
    return r


def chk_invalid_object(item, ctx):
    r = _generic(item, ctx)
    r.summary = "INVALID 객체 없음" if not r.rows else f"INVALID 객체 {len(r.rows)}개"
    return r


def chk_literal_sql(item, ctx):
    r = _generic(item, ctx)
    r.summary = "반복 Literal SQL 없음 (50회 이상 기준)" if not r.rows else f"같은 모양 SQL 50회 이상 {len(r.rows)}종"
    return r


def instance_info(ctx) -> list:
    return [[_cell(v) for v in r] for r in ctx.query(SQL_INSTANCE)]


def run(profile: Profile, ids: list[str], db_pw: str, ssh_pw: str, progress=None) -> Report:
    """progress(i, total, title) 로 진행 상황을 알린다."""
    rep = Report(profile, dt.datetime.now())
    if profile.demo:
        from . import demo
        return demo.report(profile, ids, progress)
    ctx = Context(profile, db_pw, ssh_pw)
    try:
        try:
            rep.instance = instance_info(ctx)
        except Exception:
            rep.instance = []
        for n, i in enumerate(ids):
            item = BY_ID[i]
            if progress:
                progress(n, len(ids), item.title_ko)
            rep.results.append(run_item(item, ctx))
    finally:
        ctx.close()
    return rep
