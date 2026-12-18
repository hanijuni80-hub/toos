package main

import (
	"fmt"
	"regexp"
	"strings"
)

// RequiredObjects 는 도구가 조회하는 딕셔너리 객체 목록이다.
// 쿼리를 추가하면 여기에도 추가해야 하며, grants_test.go 가 누락을 검사한다.
var RequiredObjects = []string{
	"V$INSTANCE", "V$DATABASE", "V$RECOVERY_FILE_DEST", "V$RMAN_BACKUP_JOB_DETAILS",
	"V$DIAG_ALERT_EXT", "V$SESSION", "V$RESOURCE_LIMIT", "V$ARCHIVED_LOG",
	"V$SYSMETRIC", "V$SQLSTATS",
	"DBA_TABLESPACE_USAGE_METRICS", "DBA_OBJECTS", "DBA_SCHEDULER_JOB_RUN_DETAILS", "DBA_USERS",
}

var userRe = regexp.MustCompile(`^[A-Za-z][A-Za-z0-9_$#]{0,29}$`)

// grantTarget: V$X 는 공개 동의어이므로 실제 뷰 SYS.V_$X 에 권한을 준다.
func grantTarget(obj string) string {
	if strings.HasPrefix(obj, "V$") {
		return "SYS.V_$" + obj[2:]
	}
	return "SYS." + obj
}

func GrantScript(user string) string {
	if !userRe.MatchString(user) {
		user = "ORAMON"
	}
	user = strings.ToUpper(user)
	var b strings.Builder
	fmt.Fprintf(&b, `-- oratool 최소권한 모니터링 계정 생성 스크립트 (SQL*Plus, DBA 계정으로 실행)
-- 패스워드는 스크립트에 쓰지 않고 실행 시 HIDE 프롬프트로 입력받는다.
-- 멀티테넌트: 대상 PDB에 접속해서 실행 (CDB 전체 점검은 C##계정 + CONTAINER=ALL 별도 설계)
SET VERIFY OFF
ACCEPT mon_pw CHAR PROMPT '%[1]s 패스워드: ' HIDE
CREATE USER %[1]s IDENTIFIED BY "&mon_pw";
UNDEFINE mon_pw
GRANT CREATE SESSION TO %[1]s;
`, user)
	for _, o := range RequiredObjects {
		fmt.Fprintf(&b, "GRANT SELECT ON %s TO %s;\n", grantTarget(o), user)
	}
	fmt.Fprintf(&b, `-- 테이블/쓰기/DDL 권한은 부여하지 않는다. 확인:
-- SELECT * FROM dba_sys_privs WHERE grantee = '%[1]s';
-- SELECT COUNT(*) FROM dba_tab_privs WHERE grantee = '%[1]s';
`, user)
	return b.String()
}
