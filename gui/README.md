# OraCheck GUI (Python)

Oracle 일일점검·실시간 모니터링·(예정) AWR 분석 데스크톱 프로그램. 화면을 보고 클릭해서 진행한다.

- 언어/화면: Python 3.12 + PySide6(Qt). 사용자 PC 에는 `OraCheck.exe` 하나만 있으면 된다(PyInstaller 단일 파일).
- DB 연결: python-oracledb. 기본은 **자동**: PC 에 64비트 Oracle Client(oci.dll)가 PATH/ORACLE_HOME 에 있으면 thick 모드(11g 가능), 없으면 thin 모드(12.1+, Client 불필요). `oracheck/oraclient.py`, 접속 관리 화면에서 변경.
- 현재 상태: **일일점검은 실제 동작**(DB·SSH 점검, 워드 보고서). 실시간 모니터링 이하 메뉴는 예시/준비 중. DEMO 접속은 예시 데이터.
- 일일점검 항목·SQL: `oracheck/catalog.py` (화면 순서 = 보고서 순서). CI 가 Oracle Free 컨테이너에서 모든 DB 항목을 실행해 검증한다(`tests/oracle_integration.py`).

## 화면
| 메뉴 | 내용 |
|---|---|
| 접속 관리 | 기존 계정 정보 입력(호스트·포트·서비스·계정·패스워드·암호화), 연결 테스트, 등록된 접속 목록, 점검 계정 만들기 마법사(DBA 접속 → 새 계정 → 권한 15개 확인 → 완료) |
| 일일점검 | 전체 판정, 상태별 개수, 12개 항목 표(위험·경고 먼저), 항목 설명·판정 기준·실행 SQL, HTML/JSON 저장 |
| 실시간 모니터링 | V$SYSMETRIC 지표 8개 + 추이 그래프, 대기 이벤트별 활성 세션, 오래 실행 중인 세션, 락 대기 경고, 갱신 주기·일시정지 |
| ASH Viewer | 준비 중. Instance Monitor, ASH, RAC Instance 별 모니터링, AWR Snapshot, ASH/AWR Report, Alert Log Viewer |
| SQL Analyzer | 준비 중. SQL Execution History, TOP SQL_ID 추적, SQL 별 AWR Report, SPM/SQL Profile 긴급 튜닝 |
| AWR 분석 | 준비 중. Diagnostics Pack 라이선스 옵트인 안내 |

## 개발 실행
```
cd gui
python -m pip install -r requirements.txt
python run_oracheck.py
```

## exe 빌드
GitHub Actions `build-gui` 워크플로가 Windows 에서 `pyinstaller --onefile --windowed` 로 빌드해
`OraCheck-windows.zip`(OraCheck.exe + 사용방법.txt) 을 아티팩트로 올린다.

## 지켜야 할 것 (Go 프로토타입과 같은 원칙)
- 패스워드는 화면 입력으로만 받고, 로그·설정파일·리포트·오류 메시지에 남기지 않는다. 저장은 Windows 자격 증명 관리자.
- 점검·모니터링 SQL 은 코드에 고정된 SELECT 만. DB 를 바꾸는 SQL 은 "점검 계정 만들기" 에서만, 사용자 확인 후 실행.
- Diagnostics Pack 객체(DBA_HIST_*, V$ACTIVE_SESSION_HISTORY)는 DB 별 옵트인 후에만 조회.
