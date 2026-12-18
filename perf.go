package main

import (
	"context"
	"fmt"
	"io"
	"strings"
)

// v$sqlstats 는 라이브러리 캐시 래치 부담이 적고 Diagnostics Pack 라이선스가 필요 없다.
// ORDER BY 컬럼은 화이트리스트에서만 선택한다(SQL 인젝션 방지).
var perfOrder = map[string]string{
	"elapsed": "elapsed_time",
	"cpu":     "cpu_time",
	"gets":    "buffer_gets",
	"reads":   "disk_reads",
	"execs":   "executions",
}

func topSQLQuery(col string) string {
	return `SELECT sql_id, executions, ROUND(elapsed_time / 1e6, 2), ROUND(cpu_time / 1e6, 2),
       buffer_gets, disk_reads,
       ROUND(elapsed_time / NULLIF(executions, 0) / 1000, 2),
       SUBSTR(REPLACE(REPLACE(sql_text, CHR(10), ' '), CHR(13), ' '), 1, 70)
  FROM v$sqlstats
 ORDER BY ` + col + ` DESC FETCH FIRST :1 ROWS ONLY`
}

func RunTopSQL(ctx context.Context, db *DB, by string, top int, w io.Writer) error {
	col, ok := perfOrder[by]
	if !ok {
		return fmt.Errorf("-by 는 elapsed|cpu|gets|reads|execs 중 하나")
	}
	if top < 1 || top > 100 {
		top = 10
	}
	rows, err := db.Query(ctx, topSQLQuery(col), top)
	if err != nil {
		return err
	}
	defer rows.Close()
	fmt.Fprintf(w, "== Top %d SQL (정렬: %s, 출처: v$sqlstats, 인스턴스 기동 이후 누적) ==\n", top, by)
	fmt.Fprintf(w, "%-14s %10s %10s %10s %12s %10s %10s  %s\n", "SQL_ID", "EXECS", "ELAP(s)", "CPU(s)", "GETS", "READS", "ms/EXEC", "SQL_TEXT")
	fmt.Fprintln(w, strings.Repeat("-", 130))
	for rows.Next() {
		var id, txt string
		var ex, ela, cpu, gets, reads float64
		var per *float64
		if err := rows.Scan(&id, &ex, &ela, &cpu, &gets, &reads, &per, &txt); err != nil {
			return db.redact(err)
		}
		p := "-"
		if per != nil {
			p = fmt.Sprintf("%.2f", *per)
		}
		fmt.Fprintf(w, "%-14s %10.0f %10.2f %10.2f %12.0f %10.0f %10s  %s\n", id, ex, ela, cpu, gets, reads, p, txt)
	}
	return db.redact(rows.Err())
}
