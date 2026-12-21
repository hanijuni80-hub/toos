"""외관 시연용 예시 데이터. 실제 DB 연결 기능을 붙이면 이 파일 대신 쿼리 결과를 쓴다.

점검 항목·판정 기준·SQL 은 Go 프로토타입(checks.go)과 같다.
"""

PROFILES = [
    {"name": "PRODDB", "env": "운영", "host": "dbsrv01.corp.local", "port": 1521,
     "service": "PRODDB", "user": "ORAMON", "enc": "TCPS", "last": "2026-12-21 08:30", "state": "위험 1 · 경고 2"},
    {"name": "STGDB", "env": "검증", "host": "stgdb01.corp.local", "port": 1521,
     "service": "STGDB", "user": "ORAMON", "enc": "NNE", "last": "2026-12-20 08:30", "state": "모두 정상"},
    {"name": "DEVDB", "env": "개발", "host": "devdb01.corp.local", "port": 1521,
     "service": "DEVPDB", "user": "ORAMON", "enc": "없음", "last": "-", "state": "점검 기록 없음"},
]

# (id, 항목, 상태, 결과 요약, 다음에 할 일, 무엇을 보나, 판정 기준, 상세 목록, SQL, 소요)
CHECKS = [
    ("tablespace", "테이블스페이스 사용률", "CRIT",
     "7개, 최고 USERS 96.2% (최대 확장 크기 기준)",
     "USERS 에 데이터파일을 추가하거나 불필요한 데이터를 정리하세요. 가득 차면 저장 업무가 멈춥니다.",
     "데이터가 저장되는 공간(테이블스페이스)마다, 자동 확장 한도까지 고려해 얼마나 찼는지 봅니다.",
     [("정상", "85% 미만"), ("경고", "85% 이상"), ("위험", "95% 이상")],
     ["USERS 96.2% (위험)", "SOE_DATA 87.4% (경고)", "나머지 5개는 85% 미만"],
     "SELECT tablespace_name, ROUND(used_percent, 1)\n  FROM dba_tablespace_usage_metrics\n ORDER BY used_percent DESC",
     "0.86초"),
    ("backup", "RMAN 백업", "WARN",
     "최근 성공 2026-12-20 02:14 (30시간 전), 24시간 내 실패 1건",
     "어젯밤 백업이 실패했습니다. 백업 로그를 확인하고 오늘 안에 다시 실행하세요.",
     "마지막으로 성공한 DB 전체/증분 백업이 언제인지, 최근 24시간 안에 실패가 있었는지 봅니다.",
     [("정상", "26시간 이내 성공"), ("경고", "26시간 경과 또는 24시간 내 실패"), ("위험", "74시간 경과 또는 성공 기록 없음")],
     ["마지막 성공: 2026-12-20 02:14 (DB INCR)", "실패: 2026-12-21 02:10 (DB INCR)"],
     "SELECT MAX(CASE WHEN status LIKE 'COMPLETED%' THEN end_time END),\n"
     "       SUM(CASE WHEN status = 'FAILED' AND start_time > SYSDATE - 1 THEN 1 ELSE 0 END)\n"
     "  FROM v$rman_backup_job_details\n WHERE input_type IN ('DB FULL', 'DB INCR')",
     "0.31초"),
    ("alert_log", "경고 로그(Alert log) ORA- 오류", "WARN",
     "ORA- 메시지 14건 (상위 10종)",
     "ORA-01555 가 반복됩니다. 오래 걸리는 조회와 UNDO 보존 시간을 DBA 와 확인하세요.",
     "최근 24시간 동안 DB 경고 로그에 기록된 ORA- 오류를 종류별로 셉니다.",
     [("정상", "ORA- 없음"), ("경고", "ORA- 있음"), ("위험", "ORA-00600 / 07445 / 04031")],
     ["[9회] ORA-01555: snapshot too old", "[3회] ORA-03136: inbound connection timed out", "[2회] ORA-00060: deadlock detected"],
     "SELECT SUBSTR(message_text, 1, 160), COUNT(*) FROM v$diag_alert_ext\n"
     " WHERE originating_timestamp > SYSTIMESTAMP - INTERVAL '1' DAY\n   AND message_text LIKE '%ORA-%'\n"
     " GROUP BY SUBSTR(message_text, 1, 160) ORDER BY 2 DESC FETCH FIRST 10 ROWS ONLY",
     "1.12초"),
    ("archivelog_rate", "아카이브 로그 생성량 (24시간)", "INFO",
     "38.62 GB, 41개 파일", "",
     "최근 24시간 동안 만들어진 아카이브 로그의 크기와 개수입니다. 판정 없이 추세 확인용입니다.",
     [("정보", "판정 없음")], ["평소(30~40 GB)와 비슷합니다"],
     "SELECT NVL(ROUND(SUM(blocks * block_size) / 1024 / 1024 / 1024, 2), 0), COUNT(*)\n"
     "  FROM v$archived_log\n WHERE first_time > SYSDATE - 1 AND dest_id = 1",
     "0.09초"),
    ("instance", "인스턴스 상태", "OK",
     "PROD1@dbsrv01 19.21.0.0.0, OPEN, 가동 41일 6시간", "",
     "DB 인스턴스가 열려(OPEN) 있는지와 가동 시간을 봅니다.",
     [("정상", "OPEN"), ("위험", "OPEN 이 아님")], [],
     "SELECT instance_name, host_name, version, status, startup_time FROM v$instance", "0.04초"),
    ("database", "DB 모드 / 아카이브", "OK",
     "PRODDB PRIMARY READ WRITE ARCHIVELOG", "",
     "DB 역할, 열린 모드, 아카이브 로그 모드를 봅니다. 아카이브 모드가 아니면 시점 복구가 안 됩니다.",
     [("정상", "ARCHIVELOG"), ("경고", "NOARCHIVELOG")], [],
     "SELECT name, open_mode, log_mode, database_role FROM v$database", "0.02초"),
    ("fra", "복구 영역(FRA) 사용률", "OK",
     "+RECO 42.3% (회수 가능 공간 제외)", "",
     "백업·아카이브가 저장되는 복구 영역이 얼마나 찼는지 봅니다. 회수 가능한 공간은 뺍니다.",
     [("정상", "80% 미만"), ("경고", "80% 이상"), ("위험", "90% 이상")], [],
     "SELECT name, space_limit, space_used, space_reclaimable FROM v$recovery_file_dest", "0.03초"),
    ("invalid_objects", "무효 객체(INVALID)", "OK",
     "INVALID 객체 없음", "",
     "사용자 스키마에 컴파일이 깨진(INVALID) 객체가 있는지 봅니다.",
     [("정상", "없음"), ("경고", "1개 이상")], [],
     "SELECT owner, object_type, COUNT(*) FROM dba_objects\n WHERE status = 'INVALID' AND oracle_maintained = 'N'\n"
     " GROUP BY owner, object_type ORDER BY 3 DESC", "0.47초"),
    ("blocking", "락 대기(블로킹) 세션", "OK",
     "60초 이상 대기 없음", "",
     "다른 세션에 막혀 60초 이상 기다리는 세션이 있는지 봅니다.",
     [("정상", "없음"), ("경고", "60초 이상"), ("위험", "300초 이상")], [],
     "SELECT sid, blocking_session, username, event, seconds_in_wait FROM v$session\n"
     " WHERE blocking_session IS NOT NULL AND seconds_in_wait >= 60 ORDER BY seconds_in_wait DESC", "0.05초"),
    ("resource_limit", "프로세스 / 세션 한도", "OK",
     "processes 312/1000 (31%) · sessions 340/1528 (22%)", "",
     "동시에 접속할 수 있는 프로세스·세션 한도 대비 현재 사용량을 봅니다.",
     [("정상", "80% 미만"), ("경고", "80% 이상"), ("위험", "90% 이상")], [],
     "SELECT resource_name, current_utilization, max_utilization, TRIM(limit_value)\n"
     "  FROM v$resource_limit WHERE resource_name IN ('processes', 'sessions')", "0.02초"),
    ("scheduler_jobs", "스케줄러 잡 실패 (24시간)", "OK",
     "실패한 잡 없음", "",
     "최근 24시간 동안 실패한 DB 스케줄러 잡이 있는지 봅니다.",
     [("정상", "없음"), ("경고", "있음")], [],
     "SELECT owner, job_name, COUNT(*) FROM dba_scheduler_job_run_details\n"
     " WHERE log_date > SYSTIMESTAMP - INTERVAL '1' DAY AND status <> 'SUCCEEDED'\n"
     " GROUP BY owner, job_name ORDER BY 3 DESC", "0.18초"),
    ("accounts", "계정 만료 임박 / 잠김", "OK",
     "해당 없음", "",
     "14일 안에 패스워드가 만료되거나 일시 잠긴 사용자 계정이 있는지 봅니다.",
     [("정상", "없음"), ("경고", "있음")], [],
     "SELECT username, account_status, NVL(TO_CHAR(expiry_date, 'YYYY-MM-DD'), '-') FROM dba_users\n"
     " WHERE oracle_maintained = 'N'\n   AND (expiry_date < SYSDATE + 14 OR account_status LIKE '%LOCKED(TIMED)%')\n"
     " ORDER BY expiry_date", "0.06초"),
]

# (한글 이름, Oracle 지표명, 단위, 시작값, 변동폭, 설명)
METRICS = [
    ("호스트 CPU 사용률", "Host CPU Utilization (%)", "%", 72.4, 6.0, "DB 서버 전체 CPU 가 얼마나 바쁜지"),
    ("평균 활성 세션(AAS)", "Average Active Sessions", "개", 9.6, 1.5, "동시에 일하거나 기다리는 세션 수의 평균"),
    ("DB CPU 비율", "Database CPU Time Ratio", "%", 41.8, 5.0, "DB 작업 시간 중 CPU 로 일한 비율, 낮으면 대기가 많음"),
    ("초당 실행 수", "Executions Per Sec", "회/초", 4812, 400, "SQL 이 1초에 몇 번 실행됐는지"),
    ("초당 트랜잭션", "User Transaction Per Sec", "건/초", 386.2, 30, "1초에 완료된 커밋·롤백 수"),
    ("초당 물리 읽기", "Physical Reads Per Sec", "블록/초", 2140.5, 300, "메모리에 없어 디스크에서 읽은 블록 수"),
    ("초당 Redo 생성량", "Redo Generated Per Sec", "MB/초", 1.8, 0.4, "데이터 변경 기록(Redo)이 만들어지는 양"),
    ("초당 로그온", "Logons Per Sec", "회/초", 3.2, 0.8, "새 접속 수, 갑자기 늘면 접속 폭주 의심"),
]

WAIT_EVENTS = [  # (이벤트, 대기 클래스, 세션 수, 쉬운 설명)
    ("ON CPU", "CPU", 4, "CPU 로 계산 중 (대기 아님)"),
    ("db file sequential read", "User I/O", 3, "디스크에서 한 블록씩 읽는 중 (주로 인덱스 조회)"),
    ("enq: TX - row lock contention", "Application", 2, "다른 세션이 잡은 행 잠금을 기다림"),
    ("log file sync", "Commit", 1, "커밋 내용이 디스크에 기록되길 기다림"),
    ("latch: cache buffers chains", "Concurrency", 1, "같은 데이터 블록에 여러 세션이 동시에 접근"),
    ("db file scattered read", "User I/O", 1, "여러 블록을 한꺼번에 읽는 중 (주로 전체 스캔)"),
]

SESSIONS = [  # SID, 사용자, SQL_ID, 실행 초, 이벤트
    (912, "BATCH_ETL", "4h8bq1n2v6c0m", 3846, "db file scattered read"),
    (1044, "REPORT_RO", "9fz3k7c1p2w8d", 1212, "db file sequential read"),
    (1187, "APP_USER", "3uc7t1hx0wq5n", 441, "enq: TX - row lock contention"),
    (1203, "APP_USER", "3uc7t1hx0wq5n", 436, "enq: TX - row lock contention"),
    (677, "BATCH_ETL", "0g2nm8w1yk4pz", 214, "ON CPU"),
    (1320, "APP_USER", "6dkq9p0s3vbr2", 38, "latch: cache buffers chains"),
    (455, "APP_USER", "8wy1f4h6r2tnq", 12, "db file sequential read"),
    (1408, "APP_USER", "1ma5j3x8c0rdu", 6, "ON CPU"),
    (286, "WEB_API", "5pz0v7b9k2mxs", 3, "log file sync"),
    (1511, "WEB_API", "2tz8q4g6n1ayc", 1, "ON CPU"),
]

# 점검 계정에 줄 권한 (Go 프로토타입 grants.go 의 RequiredObjects 와 같다)
REQUIRED_OBJECTS = [
    "V$INSTANCE", "V$DATABASE", "V$RECOVERY_FILE_DEST", "V$RMAN_BACKUP_JOB_DETAILS",
    "V$DIAG_ALERT_EXT", "V$SESSION", "V$RESOURCE_LIMIT", "V$ARCHIVED_LOG",
    "V$SYSMETRIC", "V$SQLSTATS",
    "DBA_TABLESPACE_USAGE_METRICS", "DBA_OBJECTS", "DBA_SCHEDULER_JOB_RUN_DETAILS", "DBA_USERS",
]


def grant_target(obj: str) -> str:
    return "SYS.V_$" + obj[2:] if obj.startswith("V$") else "SYS." + obj


def grant_preview(user: str) -> str:
    """계정 생성 화면에 보여줄 SQL 미리보기. 패스워드는 절대 넣지 않는다."""
    lines = [f'CREATE USER {user} IDENTIFIED BY "********";', f"GRANT CREATE SESSION TO {user};"]
    lines += [f"GRANT SELECT ON {grant_target(o)} TO {user};" for o in REQUIRED_OBJECTS]
    return "\n".join(lines)
