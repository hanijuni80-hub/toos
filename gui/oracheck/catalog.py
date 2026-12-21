"""일일점검 항목 목록. 순서 = 화면 순서 = 보고서 순서.

보고서 예제 두 개(기본 점검 9개 + 상세 점검)를 합친 것이다.
- kind: "db" (Oracle 조회), "ssh" (서버 명령), "pc" (이 PC 에서 확인)
- section: "basic" 은 보고서 3장 Database Basic Check 표의 한 줄, "detail" 은 별도 장(표)
- 모든 SQL 은 고정된 SELECT 이고 사용자 입력은 넣지 않는다.
"""
from dataclasses import dataclass, field


@dataclass(frozen=True)
class CheckItem:
    id: str
    title: str          # 보고서에 쓰는 영문 이름 (예제와 같게)
    title_ko: str       # 화면에 쓰는 한글 이름
    details: str        # 보고서 Check Details 열
    section: str        # "basic" | "detail"
    kind: str           # "db" | "ssh" | "pc"
    default_on: bool = True
    sql: str = ""
    columns: tuple = field(default_factory=tuple)
    note: str = ""      # 화면 도움말


# ── 3. Database Basic Check ──────────────────────────────────────────────
BASIC = [
    CheckItem("listener_process", "Listener Process Check", "리스너 프로세스", "Check the listener processes",
              "basic", "ssh", note="서버에서 tnslsnr 프로세스가 떠 있는지 봅니다 (ps -ef)."),
    CheckItem("listener_status", "Listener Status Check", "리스너 상태", "Check the listener status",
              "basic", "ssh", note="서버에서 lsnrctl status 결과를 봅니다."),
    CheckItem("tns_ping", "TNS Ping Check", "TNS 응답", "Check the tnsping status",
              "basic", "pc", note="이 PC 에서 리스너 포트(예: 1521)가 응답하는지 봅니다."),
    CheckItem("server_network", "Server Network Check", "서버 네트워크", "Check Network Ping Test to DB Server",
              "basic", "pc", note="이 PC 에서 DB 서버로 ping 을 보냅니다."),
    CheckItem("db_connection", "DATABASE Connection Check", "DB 접속", "Check the Database Connection",
              "basic", "db", note="점검 계정으로 DB 에 접속되는지 봅니다."),
    CheckItem("tablespace_check", "TABLESPACE USAGE Check", "테이블스페이스 사용률", "Check the usage of tablespace",
              "basic", "db", note="최대 확장 크기 기준 사용률(MAX_RT)이 기준값 이상인 테이블스페이스가 있으면 Abnormal."),
    CheckItem("alert_log", "Oracle ALERT Log Check", "Alert 로그 오류", "Check the error status of the Oracle alert log",
              "basic", "db", note="최근 24시간 Alert 로그의 ORA- 오류를 봅니다.",
              sql="SELECT TO_CHAR(originating_timestamp, 'YYYY-MM-DD HH24:MI:SS'), SUBSTR(message_text, 1, 200)\n"
                  "  FROM v$diag_alert_ext\n"
                  " WHERE originating_timestamp > SYSTIMESTAMP - INTERVAL '1' DAY\n"
                  "   AND message_text LIKE '%ORA-%'\n"
                  " ORDER BY originating_timestamp DESC",
              columns=("TIME", "MESSAGE")),
    CheckItem("export_backup", "Export Backup Check", "Export 백업 로그", "Check the Export Backup log",
              "basic", "ssh", note="접속 관리에 적은 Export 로그 폴더의 최신 로그가 정상 종료됐는지 봅니다."),
    CheckItem("filesystem_check", "Server File System Check", "서버 파일시스템", "Check the usage of Server File System",
              "basic", "ssh", note="df 결과에서 사용률이 기준값 이상인 파일시스템이 있으면 Abnormal."),
]

# ── 상세 점검 (각각 보고서의 한 장) ────────────────────────────────────────
DETAIL = [
    CheckItem("library_cache", "Library Cache Get Hit Ratio", "Library Cache 적중률", "", "detail", "db",
              sql="SELECT TO_CHAR(SYSDATE, 'MM/DD/YYYY HH24:MI:SS'), inst_id,\n"
                  "       TO_CHAR(ROUND(SUM(gethits) / NULLIF(SUM(gets), 0) * 100, 3), 'FM990.000') || '%'\n"
                  "  FROM gv$librarycache GROUP BY inst_id ORDER BY inst_id",
              columns=("Check Time", "INST_ID", "Library Cache Get Hit Ratio (%)")),
    CheckItem("dictionary_cache", "Dictionary Cache Hit Ratio", "Dictionary Cache 적중률", "", "detail", "db",
              sql="SELECT TO_CHAR(SYSDATE, 'MM/DD/YYYY HH24:MI:SS'), inst_id,\n"
                  "       TO_CHAR(ROUND((1 - SUM(getmisses) / NULLIF(SUM(gets), 0)) * 100, 3), 'FM990.000') || '%'\n"
                  "  FROM gv$rowcache GROUP BY inst_id ORDER BY inst_id",
              columns=("Check Time", "INST_ID", "Dictionary Cache Hit Ratio (%)")),
    CheckItem("buffer_cache", "Buffer Cache Hit Ratio", "Buffer Cache 적중률", "", "detail", "db",
              sql="SELECT TO_CHAR(SYSDATE, 'MM/DD/YYYY HH24:MI:SS'), inst_id,\n"
                  "       SUM(DECODE(name, 'session logical reads', value)),\n"
                  "       SUM(DECODE(name, 'physical reads', value)),\n"
                  "       SUM(DECODE(name, 'physical reads direct', value)),\n"
                  "       SUM(DECODE(name, 'physical reads direct (lob)', value))\n"
                  "  FROM gv$sysstat\n"
                  " WHERE name IN ('session logical reads', 'physical reads', 'physical reads direct', 'physical reads direct (lob)')\n"
                  " GROUP BY inst_id ORDER BY inst_id",
              columns=("Check Time", "INST_ID", "Logical Reads", "Physical Reads", "Physical Reads Direct",
                       "Physical Reads Direct (LOB)", "Buffer Cache Hit Ratio (%)")),
    CheckItem("memory_sort", "Memory Sort Ratio", "메모리 정렬 비율", "", "detail", "db",
              sql="SELECT inst_id, SUM(DECODE(name, 'sorts (memory)', value)), SUM(DECODE(name, 'sorts (disk)', value))\n"
                  "  FROM gv$sysstat WHERE name IN ('sorts (memory)', 'sorts (disk)')\n"
                  " GROUP BY inst_id ORDER BY inst_id",
              columns=("INST_ID", "Sort (memory)", "Sort (disk)", "Memory Sort Ratio (%)")),
    CheckItem("session_count", "Current Session Count", "현재 세션 수", "", "detail", "db",
              sql="SELECT TO_CHAR(SYSDATE, 'MM/DD/YYYY HH24:MI:SS'), inst_id, COUNT(*),\n"
                  "       SUM(CASE WHEN status = 'ACTIVE' AND type = 'USER' THEN 1 ELSE 0 END)\n"
                  "  FROM gv$session GROUP BY inst_id ORDER BY inst_id",
              columns=("Check Time", "INST_ID", "Total Sessions", "Active Sessions")),
    CheckItem("parsing_rate", "Parsing Rate", "파싱 비율", "", "detail", "db",
              sql="SELECT inst_id, SUM(DECODE(name, 'parse count (total)', value)),\n"
                  "       SUM(DECODE(name, 'parse count (hard)', value)), SUM(DECODE(name, 'execute count', value))\n"
                  "  FROM gv$sysstat WHERE name IN ('parse count (total)', 'parse count (hard)', 'execute count')\n"
                  " GROUP BY inst_id ORDER BY inst_id",
              columns=("INST_ID", "Soft Parses (%)", "Hard Parses (%)", "No Parse (%)")),
    CheckItem("logfile_list", "Logfile List", "Redo 로그 파일", "", "detail", "db",
              sql="SELECT l.thread#, l.group#, f.member, l.bytes / 1024 / 1024, l.status\n"
                  "  FROM v$log l JOIN v$logfile f ON f.group# = l.group#\n"
                  " ORDER BY l.thread#, l.group#, f.member",
              columns=("THREAD#", "GROUP#", "MEMBER", "MB", "STATUS")),
    CheckItem("invalid_object", "Invalid Object", "무효 객체", "", "detail", "db",
              sql="SELECT owner, object_type, object_name, TO_CHAR(last_ddl_time, 'YYYY-MM-DD HH24:MI'),\n"
                  "       TO_CHAR(created, 'YYYY-MM-DD HH24:MI')\n"
                  "  FROM dba_objects\n"
                  " WHERE status = 'INVALID' AND owner NOT IN ('SYS', 'SYSTEM', 'PUBLIC', 'XDB', 'MDSYS', 'CTXSYS', 'ORDSYS', 'WMSYS', 'OLAPSYS', 'EXFSYS', 'DBSNMP', 'APEX_PUBLIC_USER')\n"
                  " ORDER BY owner, object_type, object_name",
              columns=("OWNER", "OBJECT_TYPE", "OBJECT_NAME", "LAST_DDL_TIME", "CREATED")),
    CheckItem("tablespace_usage", "Tablespace Usage", "테이블스페이스 사용 현황", "", "detail", "db",
              sql="SELECT d.tablespace_name,\n"
                  "       ROUND(d.total_mb), ROUND(d.max_mb), ROUND(d.total_mb - NVL(f.free_mb, 0)), ROUND(NVL(f.free_mb, 0))\n"
                  "  FROM (SELECT tablespace_name, SUM(bytes) / 1048576 total_mb,\n"
                  "               SUM(GREATEST(bytes, DECODE(autoextensible, 'YES', maxbytes, bytes))) / 1048576 max_mb\n"
                  "          FROM dba_data_files GROUP BY tablespace_name) d\n"
                  "  LEFT JOIN (SELECT tablespace_name, SUM(bytes) / 1048576 free_mb FROM dba_free_space GROUP BY tablespace_name) f\n"
                  "    ON f.tablespace_name = d.tablespace_name\n"
                  "UNION ALL\n"
                  "SELECT h.tablespace_name, ROUND(SUM(h.bytes_used + h.bytes_free) / 1048576),\n"
                  "       ROUND(SUM(h.bytes_used + h.bytes_free) / 1048576), ROUND(SUM(h.bytes_used) / 1048576),\n"
                  "       ROUND(SUM(h.bytes_free) / 1048576)\n"
                  "  FROM v$temp_space_header h GROUP BY h.tablespace_name\n"
                  " ORDER BY 1",
              columns=("TBS_NAME", "TOTAL(M)", "MAX_TOT(M)", "USED(M)", "FREE(M)", "MAX_FREE(M)", "RATIO(%)", "MAX_RT(%)")),
    CheckItem("log_switch", "Daily Log Switch Count", "일별 로그 스위치 횟수", "", "detail", "db",
              sql="SELECT thread#, TO_CHAR(TRUNC(first_time), 'MM/DD/YYYY'), COUNT(*)\n"
                  "  FROM v$log_history WHERE first_time > TRUNC(SYSDATE) - 14\n"
                  " GROUP BY thread#, TRUNC(first_time) ORDER BY thread#, TRUNC(first_time)",
              columns=("THREAD#", "Date", "Count")),
    CheckItem("datafile_list", "Datafile List", "데이터파일 목록", "", "detail", "db",
              sql="SELECT tablespace_name, file_name, ROUND(bytes / 1048576), autoextensible\n"
                  "  FROM dba_data_files ORDER BY tablespace_name, file_name",
              columns=("TBS_NAME", "FILE_NAME", "MB", "AUTOEXT")),
    CheckItem("filesystem_usage", "Filesystem Usage", "파일시스템 사용 현황", "", "detail", "ssh",
              note="SSH 로 df -Pm 을 실행해 마운트별 사용량을 가져옵니다.",
              columns=("MOUNTED", "SIZE(MB)", "USED(MB)", "AVAIL(MB)", "USED(%)")),
    CheckItem("literal_sql", "Literal SQL", "Literal SQL", "", "detail", "db", default_on=False,
              note="바인드 변수 없이 값만 바꿔 반복 실행되는 SQL 을 찾습니다. 공유 풀 전체를 훑어 부하가 있어 기본으로 제외합니다.",
              sql="SELECT * FROM (\n"
                  "  SELECT COUNT(*) cnt, MAX(parsing_schema_name), MAX(sql_id), MAX(SUBSTR(sql_text, 1, 120))\n"
                  "    FROM v$sqlarea WHERE force_matching_signature <> 0\n"
                  "   GROUP BY force_matching_signature HAVING COUNT(*) >= 50\n"
                  "   ORDER BY cnt DESC)\n"
                  " WHERE ROWNUM <= 20",
              columns=("COUNT", "SCHEMA", "SAMPLE SQL_ID", "SQL_TEXT")),
]

ITEMS = BASIC + DETAIL
BY_ID = {i.id: i for i in ITEMS}

KIND_LABEL = {"db": "DB", "ssh": "SSH", "pc": "PC"}

# 판정 기준값 (Normal/Abnormal)
TS_ABNORMAL_PCT = 90.0       # 테이블스페이스 MAX_RT
FS_ABNORMAL_PCT = 90.0       # 파일시스템 USED%
EXPORT_MAX_AGE_H = 26        # Export 로그가 이보다 오래되면 Abnormal

# 점검 계정에 줄 권한: 위 SQL 이 읽는 객체 전부
REQUIRED_OBJECTS = [
    "V$INSTANCE", "GV$INSTANCE", "V$DATABASE", "V$DIAG_ALERT_EXT",
    "GV$LIBRARYCACHE", "GV$ROWCACHE", "GV$SYSSTAT", "GV$SESSION",
    "V$LOG", "V$LOGFILE", "V$LOG_HISTORY", "V$TEMP_SPACE_HEADER", "V$SQLAREA",
    "DBA_OBJECTS", "DBA_DATA_FILES", "DBA_FREE_SPACE",
]


def grant_target(obj: str) -> str:
    if obj.startswith("GV$"):
        return "SYS.GV_$" + obj[3:]
    if obj.startswith("V$"):
        return "SYS.V_$" + obj[2:]
    return "SYS." + obj


def grant_preview(user: str) -> str:
    """계정 생성 화면의 SQL 미리보기. 패스워드는 넣지 않는다."""
    lines = [f'CREATE USER {user} IDENTIFIED BY "********";', f"GRANT CREATE SESSION TO {user};"]
    lines += [f"GRANT SELECT ON {grant_target(o)} TO {user};" for o in REQUIRED_OBJECTS]
    return "\n".join(lines)
