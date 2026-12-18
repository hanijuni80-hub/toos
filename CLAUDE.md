# oratool 개발 규칙

Oracle 일일점검·모니터링·성능분석 단일 실행파일 도구 (Go + go-ora, CGO 미사용).
설계: docs/DESIGN.md · 요구사항: docs/REQUIREMENTS.md

## 절대 규칙
- 패스워드를 명령행 인자, 환경변수, 설정파일, 로그, 오류 메시지, 리포트로 받거나 내보내지 않는다.
- DB 를 변경하는 SQL(DML/DDL/PLSQL)을 추가하지 않는다. 모든 SQL 은 상수이며 사용자 입력은 바인드 변수로만.
- 새 V$/DBA_ 객체를 쿼리하면 grants.go 의 RequiredObjects 에 추가한다.
- DBA_HIST_*, V$ACTIVE_SESSION_HISTORY 등 Diagnostics Pack 객체는 옵트인 없이 쓰지 않는다.
- CGO 를 쓰는 의존성을 추가하지 않는다(단일 바이너리 유지).

## 작업 흐름
1. 기능 추가 전 기획자 agent 로 REQUIREMENTS.md 갱신
2. SQL 변경 후 검토자, 자격증명/출력 변경 후 보안관리자, 화면/리포트 변경 시 디자이너
3. 커밋 전 테스터 (`make test`, `make dist`)
