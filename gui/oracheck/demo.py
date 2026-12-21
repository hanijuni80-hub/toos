"""DEMO 접속용 예시 결과. 실제 DB·서버 없이 화면과 워드 보고서를 확인할 때 쓴다. 모든 값은 지어낸 것이다."""
import datetime as dt
import random
import time

from . import catalog
from .catalog import BY_ID
from .runner import ABNORMAL, NORMAL, SKIPPED, Report, Result, _fmt


def _ts():
    rnd = random.Random(3)
    names = ["SYSAUX", "SYSTEM", "TEMP", "TS_APP_D01", "TS_APP_I01", "TS_HIS_D01", "TS_HIS_I01", "TS_LAB_D01",
             "TS_LAB_I01", "TS_IMG_D01", "UNDOTBS1", "USERS"]
    rows = []
    for n in names:
        mx = rnd.choice([32768, 65536, 131072, 262144])
        total = int(mx * rnd.uniform(0.3, 0.95))
        used = int(total * rnd.uniform(0.4, 0.97))
        if n == "TEMP":
            total = mx = used = 32768
        rows.append((n, total, mx, used, total - used, mx - used, used / total * 100, used / mx * 100))
    return [[n, _fmt(t), _fmt(m), _fmt(u), _fmt(f), _fmt(mf), f"{r:.1f}", f"{mr:.1f}"] for n, t, m, u, f, mf, r, mr in rows], rows


DF = [("/", 151062, 26750), ("/boot", 488, 132), ("/oracle", 201458, 46641), ("/home", 417881, 18262),
      ("/arch", 200450, 114565), ("/backup", 4030570, 3748430), ("/oradata01", 3022644, 2417017), ("/oradata02", 3022644, 2160640)]


def _df():
    rows = []
    for m, s, u in DF:
        a = s - u
        rows.append((m, s, u, a, u / s * 100))
    return [[m, _fmt(s), _fmt(u), _fmt(a), f"{p:.1f}"] for m, s, u, a, p in rows], rows


def build(item_id: str) -> Result:
    now = dt.datetime.now().strftime("%m/%d/%Y %H:%M:%S")
    it = BY_ID[item_id]
    cols = it.columns
    if item_id == "listener_process":
        return Result(item_id, NORMAL, "tnslsnr 프로세스 1개", ("PROCESS",),
                      [["oracle  4021  1  0 Dec01 ?  00:12:31 /oracle/product/19c/bin/tnslsnr LISTENER -inherit"]])
    if item_id == "listener_status":
        return Result(item_id, NORMAL, "lsnrctl status 정상", ("OUTPUT",),
                      [["Service \"DEMODB\" has 1 instance(s)."], ["The command completed successfully"]])
    if item_id == "tns_ping":
        return Result(item_id, NORMAL, "demo-db01:1521 응답 3ms")
    if item_id == "server_network":
        return Result(item_id, NORMAL, "패킷: 보냄 = 3, 받음 = 3, 손실 = 0 (0% 손실) / 평균 = 1ms")
    if item_id == "db_connection":
        return Result(item_id, NORMAL, "접속 성공 · Oracle Database 19c Enterprise Edition Release 19.0.0.0.0")
    if item_id == "tablespace_check":
        table, raw = _ts()
        bad = [r for r in raw if r[7] >= catalog.TS_ABNORMAL_PCT and not r[0].startswith(("TEMP", "UNDO"))]
        if bad:
            return Result(item_id, ABNORMAL, ", ".join(f"{r[0]} {r[7]:.1f}%" for r in bad), BY_ID["tablespace_usage"].columns,
                          [t for t in table if t[0] in {b[0] for b in bad}])
        top = max(raw, key=lambda r: r[7] if not r[0].startswith(("TEMP", "UNDO")) else 0)
        return Result(item_id, NORMAL, f"{len(raw)}개 모두 {catalog.TS_ABNORMAL_PCT:.0f}% 미만 (최고 {top[0]} {top[7]:.1f}%)")
    if item_id == "alert_log":
        return Result(item_id, ABNORMAL, "최근 24시간 ORA- 메시지 2건", cols, [
            [dt.datetime.now().strftime("%Y-%m-%d") + " 03:12:44", "ORA-01555: snapshot too old: rollback segment number 7 with name \"_SYSSMU7$\" too small"],
            [dt.datetime.now().strftime("%Y-%m-%d") + " 02:40:05", "ORA-03136: inbound connection timed out"]])
    if item_id == "export_backup":
        return Result(item_id, NORMAL, f"/backup/export/exp_full_{dt.date.today():%Y%m%d}.log ({dt.date.today():%Y-%m-%d} 02:31)",
                      ("LAST LINES",), [["Job \"SYSTEM\".\"SYS_EXPORT_FULL_01\" successfully completed at 02:31:07"]])
    if item_id == "filesystem_check":
        table, raw = _df()
        bad = [r for r in raw if r[4] >= catalog.FS_ABNORMAL_PCT]
        return Result(item_id, ABNORMAL if bad else NORMAL,
                      ", ".join(f"{r[0]} {r[4]:.0f}%" for r in bad) if bad else "모두 정상",
                      BY_ID["filesystem_usage"].columns, [t for t in table if t[0] in {b[0] for b in bad}])
    if item_id == "library_cache":
        return Result(item_id, NORMAL, "INST 1: 98.017%", cols, [[now, "1", "98.017%"]])
    if item_id == "dictionary_cache":
        return Result(item_id, NORMAL, "INST 1: 98.904%", cols, [[now, "1", "98.904%"]])
    if item_id == "buffer_cache":
        return Result(item_id, NORMAL, "INST 1: 91.23%", cols,
                      [[now, "1", "9,458,996,305,104", "829,341,439,395", "709,576,612,984", "8,242,180,973", "91.23%"]])
    if item_id == "memory_sort":
        return Result(item_id, NORMAL, "INST 1: 100%", cols, [["1", "45,509,701,386", "2,234", "100%"]])
    if item_id == "session_count":
        return Result(item_id, NORMAL, "INST 1: 전체 176, 활성 30", cols, [[now, "1", "176", "30"]])
    if item_id == "parsing_rate":
        return Result(item_id, NORMAL, "INST 1: Hard 0.185%", cols, [["1", "17.194", "0.185", "82.621"]])
    if item_id == "logfile_list":
        rows = []
        for g in range(1, 5):
            for m in (1, 2):
                rows.append(["1", str(g), f"/oradata0{m}/DEMODB/redo{g:02d}_{m:02d}.log", "1,024", "CURRENT" if g == 3 else "INACTIVE"])
        return Result(item_id, NORMAL, f"{len(rows)}개", cols, rows)
    if item_id == "invalid_object":
        return Result(item_id, NORMAL, "INVALID 객체 없음", cols, [])
    if item_id == "tablespace_usage":
        table, raw = _ts()
        return Result(item_id, NORMAL, f"{len(raw)}개", cols, table)
    if item_id == "log_switch":
        rnd = random.Random(5)
        rows = [["1", (dt.date.today() - dt.timedelta(days=d)).strftime("%m/%d/%Y"), str(rnd.randint(16, 24))] for d in range(13, -1, -1)]
        return Result(item_id, NORMAL, "최근 14일", cols, rows)
    if item_id == "datafile_list":
        table, raw = _ts()
        rows = []
        for r in raw:
            if r[0] == "TEMP":
                continue
            n = max(1, r[1] // 32767 + 1)
            for k in range(1, n + 1):
                rows.append([r[0], f"/oradata0{k % 2 + 1}/DEMODB/{r[0].lower()}_{k:02d}.dbf", _fmt(min(32767, r[1])), "YES" if k == n else "NO"])
        return Result(item_id, NORMAL, f"{len(rows)}개", cols, rows)
    if item_id == "filesystem_usage":
        table, raw = _df()
        return Result(item_id, NORMAL, f"{len(raw)}개", cols, table)
    if item_id == "literal_sql":
        return Result(item_id, NORMAL, "같은 모양 SQL 50회 이상 2종", cols, [
            ["1,284", "APP_USER", "7h2kq9x1m4bcd", "SELECT * FROM order_item WHERE order_no = '20261221-00312'"],
            ["311", "APP_USER", "2bp8s0d3n5wrt", "UPDATE patient_visit SET status = 'D' WHERE visit_id = 88123"]])
    return Result(item_id, SKIPPED, "예시 없음")


def report(profile, ids, progress=None) -> Report:
    rep = Report(profile, dt.datetime.now())
    rep.instance = [["DEMODB", "1", "DEMODB", "demo-db01", "19.0.0.0.0", "2026/11/02 03:10:22", "NO", "ARCHIVELOG"]]
    for n, i in enumerate(ids):
        if progress:
            progress(n, len(ids), BY_ID[i].title_ko)
        time.sleep(0.08)
        rep.results.append(build(i))
    return rep
