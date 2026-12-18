# oratool 설계 문서

상태: 초안 v0.1 (프로토타입 기준) · 기준 요구사항: [REQUIREMENTS.md](REQUIREMENTS.md)

## 1. 목표
- Oracle DB 의 **일일점검, 실시간 모니터링, 성능분석**을 하나의 도구로 제공한다.
- **실행파일 하나**를 복사해서 어디서든(Windows/Linux/macOS) 바로 실행한다. Oracle Client, Java, Python 설치 불필요.
- **보안상 허점이 없어야 한다.** 특히 패스워드가 어디에도 평문으로 노출되지 않는다.
- 도구는 **읽기 전용**이다. DB 를 변경하지 않는다.

## 2. 기술 선택

| 항목 | 선택 | 이유 |
|---|---|---|
| 언어 | Go 1.26 | 정적 링크 단일 바이너리, 크로스 컴파일 간단, 메모리 안전 |
| Oracle 드라이버 | [go-ora v2](https://github.com/sijms/go-ora) (순수 Go) | Instant Client/OCI 불필요, CGO 미사용. TCPS·Native Network Encryption·Wallet 지원 |
| 자격증명 저장 | [go-keyring](https://github.com/zalando/go-keyring) + 자체 암호화 볼트 | Windows 자격 증명 관리자, macOS 키체인, Linux Secret Service. 헤드리스 Linux 는 볼트 |
| 볼트 암호화 | Argon2id(64MiB, t=3) + AES-256-GCM | 표준 라이브러리 + x/crypto 만 사용 |
| CLI | 표준 `flag` | 의존성 최소화(공급망 공격면 축소) |

대안 검토: Python+PyInstaller(바이너리 크고 백신 오탐 잦음), Java(런타임 필요), C#/.NET single-file(가능하나 Linux 배포 크기·호환 부담), godror(OCI 필요 → 단일 파일 불가). → Go + go-ora 가 요구에 가장 맞다.

빌드 결과(프로토타입): OS별 약 22MB 정적 바이너리 5종 (windows/amd64, linux/amd64·arm64, darwin/amd64·arm64). `make dist` 가 SHA256SUMS 도 생성한다.

## 3. 보안 설계

### 3.1 패스워드가 들어오는 길 (허용 목록)
| 경로 | 허용 | 비고 |
|---|---|---|
| 터미널 프롬프트(에코 없음) | O | 기본. 등록 시 두 번 입력 확인 |
| 표준입력 `-password-stdin` | O | 자동화용 (`docker login` 과 같은 방식) |
| 명령행 인자 | **X** | `ps`, 셸 히스토리, 작업 스케줄러 기록에 남음 |
| 환경변수 | **X** | `/proc/<pid>/environ`, 크래시 덤프, CI 로그에 남음 |
| 설정파일 평문 | **X** | `profiles.json` 구조체에 비밀 필드 자체가 없음 (테스트로 강제) |

### 3.2 저장
1. **OS 키스토어 우선**: Windows 는 자격 증명 관리자(DPAPI 로 사용자 계정에 묶여 암호화), macOS 는 키체인, Linux 데스크톱은 Secret Service.
2. **암호화 볼트(대체)**: 키스토어가 없는 서버에서 `vault.json` 에 Argon2id+AES-256-GCM 으로 저장. 항목마다 무작위 솔트·논스. 마스터 패스워드가 틀리거나 파일이 변조되면 복호화 실패(GCM 인증).
3. 설정 디렉터리 0700, 파일 0600, 원자적 쓰기. `ORATOOL_HOME` 으로 위치 지정 가능(USB 등 포터블 실행).

### 3.3 사용 중 노출 방지
- 오류 메시지에서 패스워드(원문·URL 인코딩)와 연결 문자열을 `****` 로 치환.
- go-ora 트레이스 옵션을 켜지 않는다.
- HTML 리포트는 `html/template` 자동 이스케이프 + CSP(`default-src 'none'`), 외부 리소스 없음 → DB 에서 온 문자열(alert 메시지 등)로 인한 XSS 차단.
- 리포트 파일은 0600 으로 생성.
- 비밀은 `[]byte` 로 다루고 사용 후 0 으로 덮어쓴다. **한계**: go-ora 가 연결 문자열(string)을 받으므로 그 사본은 GC 전까지 메모리에 남는다. 프로세스 메모리 덤프 권한이 있는 공격자는 범위 밖으로 둔다.

### 3.4 DB 측 최소 권한
- 전용 계정(`ORAMON`)에 `CREATE SESSION` + 사용하는 V$/DBA_ 객체별 `SELECT` 만 부여. `SELECT ANY DICTIONARY`·`SELECT_CATALOG_ROLE`·DML/DDL 권한 없음.
- `oratool grants` 가 생성 스크립트를 출력한다. 패스워드는 SQL*Plus `ACCEPT ... HIDE` 로 받고 `SET VERIFY OFF` 로 치환 결과를 화면에 찍지 않는다.
- 쿼리가 참조하는 객체와 권한 목록이 일치하는지 단위 테스트(`TestGrantsCoverAllObjects`)가 검사한다.

### 3.5 읽기 전용 보장 (다층)
1. DB 계정에 쓰기 권한이 없음 (근본 보장).
2. 모든 SQL 은 코드에 고정된 상수. 사용자 입력 SQL 실행 기능 없음.
3. `DB` 래퍼는 Query 만 제공(Exec 없음), SELECT/WITH 이외·`;`·`FOR UPDATE` 차단.
4. ORDER BY 같은 식별자는 화이트리스트, 값은 바인드 변수.

### 3.6 전송 구간
- 프로필 옵션 `-ssl`(TCPS, 인증서 검증 켬) + `-wallet`, 또는 `-nne required`(Native Network Encryption + 무결성).
- 운영 DB 는 둘 중 하나를 필수로 권장. 기본값을 "암호화 필수"로 할지는 결정 필요(§7).

### 3.7 배포 무결성
- 릴리스마다 SHA256SUMS 제공. 향후 코드서명(Windows Authenticode) 검토.
- `govulncheck` 로 의존성 취약점 점검(보안관리자 agent).

## 4. 기능 구조

```
oratool profile add|list|remove|passwd   접속 프로필 관리 (비밀은 키스토어/볼트)
oratool check   -name N [-format text|json|html] [-out FILE]   일일점검
oratool monitor -name N [-interval 5s]   실시간 모니터링 (터미널 갱신)
oratool perf    -name N [-by elapsed|cpu|gets|reads|execs] [-top 10]   Top SQL
oratool grants  [-user ORAMON]           최소권한 계정 생성 SQL
```
종료코드 0 정상 / 1 경고 / 2 위험 / 3 실행오류 → 스케줄러·모니터링 시스템 연동.

## 5. 점검 항목 (프로토타입 구현분)
상세 기준은 REQUIREMENTS.md. 요약:

| ID | 항목 | 출처 | 판정 |
|---|---|---|---|
| instance | 인스턴스 상태·가동시간 | V$INSTANCE | OPEN 아니면 CRIT |
| database | 역할·오픈모드·아카이브 | V$DATABASE | NOARCHIVELOG 면 WARN |
| tablespace | 사용률(최대 확장 기준) | DBA_TABLESPACE_USAGE_METRICS | 85% WARN / 95% CRIT |
| fra | 복구영역 사용률 | V$RECOVERY_FILE_DEST | 80% / 90% |
| backup | 최근 RMAN DB 백업 | V$RMAN_BACKUP_JOB_DETAILS | 26h WARN / 74h CRIT, 실패 있으면 WARN |
| invalid_objects | INVALID 객체 | DBA_OBJECTS | 있으면 WARN |
| alert_log | 24h ORA- 오류 | V$DIAG_ALERT_EXT | 있으면 WARN, ORA-600/7445/4031 CRIT |
| blocking | 60초 이상 락 대기 | V$SESSION | WARN, 300초 이상 CRIT |
| resource_limit | processes/sessions 한도 | V$RESOURCE_LIMIT | 80% / 90% |
| scheduler_jobs | 24h 잡 실패 | DBA_SCHEDULER_JOB_RUN_DETAILS | 있으면 WARN |
| accounts | 14일 내 만료/일시잠김 | DBA_USERS | 있으면 WARN |
| archivelog_rate | 24h 아카이브 생성량 | V$ARCHIVED_LOG | 정보 |

모니터링: V$SYSMETRIC(60초 지표), V$SESSION 대기 이벤트별 활성 세션, 오래 실행 중 세션.
성능분석: V$SQLSTATS Top SQL.
**라이선스**: AWR/ASH(DBA_HIST_*, V$ACTIVE_SESSION_HISTORY)는 Diagnostics Pack 필요 → 기본 미사용, 향후 옵트인.

## 6. 검증 현황
- 단위 테스트: 읽기 전용 SQL 검사, 권한 목록 일치, 볼트 암복호화·변조 탐지, 오류 마스킹, 프로필에 비밀 필드 금지, 권한 스크립트.
- CLI 확인: 표준입력 등록 → profiles.json·vault.json 에 평문 없음, 권한 0600/0700, 틀린 마스터 패스워드 거부, 비터미널에서 프롬프트 거부.
- **미검증**: 실제 Oracle 접속. 컨테이너 레지스트리 제한으로 Oracle Free 이미지를 받지 못했다. 다음 단계에서 실 DB(개발/검증용)로 확인 필요.

## 7. 결정 필요
1. ~~실행 환경~~ → **결정(2026-12-18): Windows PC 에서 실행.** 패스워드는 Windows 자격 증명 관리자(DPAPI, 로그인 사용자 계정에 묶여 암호화)에 저장하는 것을 기본으로 한다. 같은 PC 의 다른 Windows 계정이나 파일만 복사해 간 사람은 복호화할 수 없다. 암호화 볼트는 자격 증명 관리자를 못 쓰는 예외 상황용으로 유지. 주 배포물은 `oratool-windows-amd64.exe`.
2. 대상 버전: 11gR2 포함 여부 (FETCH FIRST, ORACLE_MAINTAINED 는 12c+).
3. 멀티테넌트: PDB 단위 점검 vs CDB 전체(C## 공통 계정).
4. RAC: GV$ 로 전 노드 점검 필요 여부.
5. 전송 암호화를 기본 필수로 할지.
6. Diagnostics Pack 보유 여부(AWR 기반 성능분석 가능 여부).

## 8. 개발 agent (.claude/agents)
| 이름 | 역할 |
|---|---|
| 기획자 | 요구사항·점검 항목·우선순위·임계치 관리 (REQUIREMENTS.md) |
| 검토자 | Oracle SQL 정확성·부하·호환성·최소권한·라이선스 검토 |
| 보안관리자 | 자격증명 노출, 암호화, 출력 마스킹, 의존성 취약점 검토 |
| 테스터 | gofmt/vet/test, 크로스 빌드, 통합 테스트 |
| 디자이너 | CLI 출력·HTML 리포트·화면 UX |
