# oratool 요구사항 (기획 기준 문서)

관리: 기획자 agent · 다른 agent 는 이 문서를 기준으로 작업한다.

## 공통 제약
- 단일 실행파일, Oracle Client 불필요, 읽기 전용, 패스워드 비노출 (DESIGN.md §3)
- Diagnostics/Tuning Pack 객체는 기본 미사용

## 일일점검 (check)
| ID | 우선순위 | 목적 | 출처 | WARN | CRIT | 버전 | 상태 |
|---|---|---|---|---|---|---|---|
| instance | P0 | 인스턴스 가동 여부 | V$INSTANCE | - | STATUS≠OPEN | 전체 | 구현 |
| database | P0 | 아카이브 모드/역할 | V$DATABASE | NOARCHIVELOG | - | 전체 | 구현 |
| tablespace | P0 | 공간 부족 예방 | DBA_TABLESPACE_USAGE_METRICS | 85% | 95% | 11g+ | 구현 |
| fra | P0 | 아카이브 정지 예방 | V$RECOVERY_FILE_DEST | 80% | 90% | 전체 | 구현 |
| backup | P0 | 복구 가능성 | V$RMAN_BACKUP_JOB_DETAILS | 26h 경과·실패 | 74h 경과·기록 없음 | 전체 | 구현 |
| blocking | P0 | 락 경합 | V$SESSION | 60s | 300s | 전체 | 구현 |
| alert_log | P0 | 내부 오류 탐지 | V$DIAG_ALERT_EXT | ORA- 발생 | ORA-600/7445/4031 | 12c+ 권장 | 구현 |
| resource_limit | P1 | 접속 한도 | V$RESOURCE_LIMIT | 80% | 90% | 전체 | 구현 |
| invalid_objects | P1 | 배포 후 오류 | DBA_OBJECTS | >0 | - | 12c+ | 구현 |
| scheduler_jobs | P1 | 배치 실패 | DBA_SCHEDULER_JOB_RUN_DETAILS | >0 | - | 전체 | 구현 |
| accounts | P1 | 계정 만료로 인한 장애 | DBA_USERS | 14일 내 | - | 12c+ | 구현 |
| archivelog_rate | P2 | 변경량 추이 | V$ARCHIVED_LOG | - | - | 전체 | 구현 |
| dataguard_lag | P1 | 스탠바이 지연 | V$DATAGUARD_STATS | 결정 필요 | 결정 필요 | 전체 | 예정 |
| temp_usage | P1 | TEMP 부족 | V$TEMPSEG_USAGE | 결정 필요 | | 전체 | 예정 |
| undo | P2 | ORA-01555 예방 | V$UNDOSTAT | | | 전체 | 예정 |
| asm_diskgroup | P1 | ASM 공간 | V$ASM_DISKGROUP | 80% | 90% | 전체 | 예정 |

## 모니터링 (monitor)
- P0: 시스템 지표(CPU, AAS, 실행/트랜잭션 수), 대기 이벤트별 활성 세션, 장기 실행 세션 — 구현
- P1: RAC 전 노드(GV$), 임계치 초과 시 강조 표시 — 예정

## 성능분석 (perf)
- P0: Top SQL (V$SQLSTATS, 경과/CPU/읽기/실행 기준) — 구현
- P1: SQL_ID 상세(실행계획 DBMS_XPLAN.DISPLAY_CURSOR) — 예정, 권한 검토 필요
- P2: AWR 기반 기간 비교 — Diagnostics Pack 보유 시 옵트인

## 결정 필요
DESIGN.md §7 참고.

## 변경 이력
- 2026-12-18 실행 환경 확정: Windows PC (자격 증명 관리자 저장 기본) — 영향: 보안관리자, 테스터, 디자이너(Windows 콘솔 출력)
- 2026-12-18 초안 작성 (프로토타입 12개 점검 항목 기준)
