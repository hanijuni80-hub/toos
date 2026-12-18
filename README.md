# oratool

Oracle 일일점검 · 실시간 모니터링 · 성능분석을 **실행파일 하나**로. Oracle Client 설치 불필요, 읽기 전용, 패스워드 비노출.

> 프로토타입(v0.1). 실제 Oracle 접속 검증 전입니다.

## 빌드
```
make test
make dist      # dist/ 에 Windows/Linux/macOS 바이너리와 SHA256SUMS
```

## 사용
```
# 1) DBA 계정으로 최소권한 모니터링 계정 생성 (SQL*Plus)
oratool grants > create_oramon.sql

# 2) 접속 프로필 등록 - 패스워드는 프롬프트로만 입력
oratool profile add -name prod -host db01 -port 1521 -service ORCLPDB1 -user ORAMON -nne required

# 3) 일일점검
oratool check -name prod                       # 화면
oratool check -name prod -format html -out daily.html
oratool monitor -name prod -interval 5s
oratool perf -name prod -by cpu -top 20
```
자동화(cron 등): `-password-stdin` 으로 표준입력에서 읽습니다. 명령행이나 환경변수로는 받지 않습니다.

종료코드: 0 정상, 1 경고, 2 위험, 3 실행오류.

자세한 내용은 [docs/DESIGN.md](docs/DESIGN.md).
