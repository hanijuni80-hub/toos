package main

import (
	"regexp"
	"strings"
	"testing"
)

var objRe = regexp.MustCompile(`(?i)\b(v\$[a-z_]+|dba_[a-z_]+)\b`)

func allSQL() []string {
	var out []string
	for _, c := range Checks {
		out = append(out, c.SQL)
	}
	out = append(out, sqlSysMetric, sqlActiveByEvent, sqlTopSessions)
	for _, col := range perfOrder {
		out = append(out, topSQLQuery(col))
	}
	return out
}

func TestAllSQLReadOnly(t *testing.T) {
	for _, q := range allSQL() {
		if !isReadOnlySQL(q) {
			t.Errorf("읽기 전용이 아닌 SQL: %s", q)
		}
	}
}

func TestGrantsCoverAllObjects(t *testing.T) {
	have := map[string]bool{}
	for _, o := range RequiredObjects {
		have[o] = true
	}
	for _, q := range allSQL() {
		for _, m := range objRe.FindAllString(q, -1) {
			if !have[strings.ToUpper(m)] {
				t.Errorf("권한 목록(RequiredObjects)에 없는 객체: %s", m)
			}
		}
	}
}

func TestReadOnlyGuard(t *testing.T) {
	bad := []string{"DELETE FROM x", "select 1 from dual; drop table x", "SELECT * FROM t FOR UPDATE", "BEGIN NULL; END;"}
	for _, q := range bad {
		if isReadOnlySQL(q) {
			t.Errorf("차단돼야 함: %s", q)
		}
	}
}

func TestGrantScriptHasNoPasswordAndRejectsBadUser(t *testing.T) {
	s := GrantScript("x; drop user sys")
	if !strings.Contains(s, "CREATE USER ORAMON") {
		t.Error("잘못된 사용자명은 기본값으로 대체돼야 함")
	}
	if !strings.Contains(s, "SET VERIFY OFF") {
		t.Error("치환 변수 출력(VERIFY)이 꺼져 있어야 패스워드가 화면에 안 나옴")
	}
	if !strings.Contains(s, "HIDE") {
		t.Error("패스워드는 HIDE 프롬프트로 받아야 함")
	}
}
