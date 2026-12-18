package main

import (
	"context"
	"database/sql"
	"errors"
	"fmt"
	"strings"
	"time"
)

type Status string

const (
	OK    Status = "OK"
	INFO  Status = "INFO"
	WARN  Status = "WARN"
	CRIT  Status = "CRIT"
	ERROR Status = "ERROR"
)

func (s Status) rank() int {
	switch s {
	case WARN:
		return 1
	case CRIT, ERROR:
		return 2
	}
	return 0
}

type Result struct {
	ID      string   `json:"id"`
	Title   string   `json:"title"`
	Status  Status   `json:"status"`
	Summary string   `json:"summary"`
	Details []string `json:"details,omitempty"`
	Elapsed string   `json:"elapsed"`
}

type Report struct {
	Profile  string    `json:"profile"`
	Started  time.Time `json:"started"`
	Database string    `json:"database"`
	Results  []Result  `json:"results"`
}

func (r Report) ExitCode() int {
	c := 0
	for _, x := range r.Results {
		if x.Status.rank() > c {
			c = x.Status.rank()
		}
	}
	return c
}

type Check struct {
	ID    string
	Title string
	SQL   string
	Run   func(ctx context.Context, db *DB, c Check) (Status, string, []string, error)
}

// 기준값 (추후 설정파일로 분리)
var (
	tsWarn, tsCrit           = 85.0, 95.0
	fraWarn, fraCrit         = 80.0, 90.0
	resWarn, resCrit         = 80.0, 90.0
	backupWarnH, backupCritH = 26.0, 74.0
)

func pctStatus(v, warn, crit float64) Status {
	switch {
	case v >= crit:
		return CRIT
	case v >= warn:
		return WARN
	}
	return OK
}

func worst(a, b Status) Status {
	if b.rank() > a.rank() {
		return b
	}
	return a
}

var Checks = []Check{
	{ID: "instance", Title: "인스턴스 상태",
		SQL: `SELECT instance_name, host_name, version, status, startup_time FROM v$instance`,
		Run: func(ctx context.Context, db *DB, c Check) (Status, string, []string, error) {
			var name, host, ver, st string
			var startup time.Time
			if err := db.QueryRow(ctx, c.SQL, []any{&name, &host, &ver, &st, &startup}); err != nil {
				return ERROR, "", nil, err
			}
			s := OK
			if st != "OPEN" {
				s = CRIT
			}
			up := time.Since(startup).Truncate(time.Minute)
			return s, fmt.Sprintf("%s@%s %s, %s, 가동 %s", name, host, ver, st, up), nil, nil
		}},
	{ID: "database", Title: "DB 모드/아카이브",
		SQL: `SELECT name, open_mode, log_mode, database_role FROM v$database`,
		Run: func(ctx context.Context, db *DB, c Check) (Status, string, []string, error) {
			var name, open, logm, role string
			if err := db.QueryRow(ctx, c.SQL, []any{&name, &open, &logm, &role}); err != nil {
				return ERROR, "", nil, err
			}
			s := OK
			if logm != "ARCHIVELOG" {
				s = WARN
			}
			return s, fmt.Sprintf("%s %s %s %s", name, role, open, logm), nil, nil
		}},
	{ID: "tablespace", Title: "테이블스페이스 사용률",
		SQL: `SELECT tablespace_name, ROUND(used_percent, 1) FROM dba_tablespace_usage_metrics ORDER BY used_percent DESC`,
		Run: func(ctx context.Context, db *DB, c Check) (Status, string, []string, error) {
			rows, err := db.Query(ctx, c.SQL)
			if err != nil {
				return ERROR, "", nil, err
			}
			defer rows.Close()
			s, n := OK, 0
			var det []string
			maxName, maxV := "", 0.0
			for rows.Next() {
				var t string
				var v float64
				if err := rows.Scan(&t, &v); err != nil {
					return ERROR, "", nil, db.redact(err)
				}
				n++
				if v > maxV || maxName == "" {
					maxName, maxV = t, v
				}
				ps := pctStatus(v, tsWarn, tsCrit)
				s = worst(s, ps)
				if ps != OK {
					det = append(det, fmt.Sprintf("%s %.1f%% (%s)", t, v, ps))
				}
			}
			if err := rows.Err(); err != nil {
				return ERROR, "", nil, db.redact(err)
			}
			return s, fmt.Sprintf("%d개, 최고 %s %.1f%% (최대 확장 크기 기준)", n, maxName, maxV), det, nil
		}},
	{ID: "fra", Title: "FRA(복구영역) 사용률",
		SQL: `SELECT name, space_limit, space_used, space_reclaimable FROM v$recovery_file_dest`,
		Run: func(ctx context.Context, db *DB, c Check) (Status, string, []string, error) {
			var name string
			var lim, used, recl float64
			err := db.QueryRow(ctx, c.SQL, []any{&name, &lim, &used, &recl})
			if errors.Is(err, sql.ErrNoRows) || (err == nil && lim == 0) {
				return INFO, "FRA 미설정", nil, nil
			}
			if err != nil {
				return ERROR, "", nil, err
			}
			pct := (used - recl) / lim * 100
			return pctStatus(pct, fraWarn, fraCrit), fmt.Sprintf("%s %.1f%% (회수가능 제외)", name, pct), nil, nil
		}},
	{ID: "backup", Title: "RMAN 백업",
		SQL: `SELECT MAX(CASE WHEN status LIKE 'COMPLETED%' THEN end_time END),
       SUM(CASE WHEN status = 'FAILED' AND start_time > SYSDATE - 1 THEN 1 ELSE 0 END)
  FROM v$rman_backup_job_details
 WHERE input_type IN ('DB FULL', 'DB INCR')`,
		Run: func(ctx context.Context, db *DB, c Check) (Status, string, []string, error) {
			var last sql.NullTime
			var failed sql.NullFloat64
			if err := db.QueryRow(ctx, c.SQL, []any{&last, &failed}); err != nil {
				return ERROR, "", nil, err
			}
			if !last.Valid {
				return CRIT, "성공한 DB 백업 기록 없음", nil, nil
			}
			h := time.Since(last.Time).Hours()
			s := OK
			if h >= backupCritH {
				s = CRIT
			} else if h >= backupWarnH {
				s = WARN
			}
			if failed.Float64 > 0 {
				s = worst(s, WARN)
			}
			return s, fmt.Sprintf("최근 성공 %s (%.0f시간 전), 24시간 내 실패 %d건", last.Time.Format("2006-01-02 15:04"), h, int(failed.Float64)), nil, nil
		}},
	{ID: "invalid_objects", Title: "INVALID 객체",
		SQL: `SELECT owner, object_type, COUNT(*) FROM dba_objects
 WHERE status = 'INVALID' AND oracle_maintained = 'N'
 GROUP BY owner, object_type ORDER BY 3 DESC`,
		Run: listCheck(WARN, "INVALID 객체 없음", "%s.%s %v개"),
	},
	{ID: "alert_log", Title: "Alert log ORA- 오류(24시간)",
		SQL: `SELECT SUBSTR(message_text, 1, 160), COUNT(*) FROM v$diag_alert_ext
 WHERE originating_timestamp > SYSTIMESTAMP - INTERVAL '1' DAY
   AND message_text LIKE '%ORA-%'
 GROUP BY SUBSTR(message_text, 1, 160) ORDER BY 2 DESC FETCH FIRST 10 ROWS ONLY`,
		Run: func(ctx context.Context, db *DB, c Check) (Status, string, []string, error) {
			rows, err := db.Query(ctx, c.SQL)
			if err != nil {
				return ERROR, "", nil, err
			}
			defer rows.Close()
			s, total := OK, 0
			var det []string
			for rows.Next() {
				var msg string
				var n int
				if err := rows.Scan(&msg, &n); err != nil {
					return ERROR, "", nil, db.redact(err)
				}
				total += n
				ms := WARN
				if strings.Contains(msg, "ORA-00600") || strings.Contains(msg, "ORA-07445") || strings.Contains(msg, "ORA-04031") {
					ms = CRIT
				}
				s = worst(s, ms)
				det = append(det, fmt.Sprintf("[%d회] %s", n, strings.TrimSpace(msg)))
			}
			if err := rows.Err(); err != nil {
				return ERROR, "", nil, db.redact(err)
			}
			if total == 0 {
				return OK, "ORA- 오류 없음", nil, nil
			}
			return s, fmt.Sprintf("ORA- 메시지 %d건 (상위 10종)", total), det, nil
		}},
	{ID: "blocking", Title: "락 대기(블로킹) 세션",
		SQL: `SELECT sid, blocking_session, username, event, seconds_in_wait FROM v$session
 WHERE blocking_session IS NOT NULL AND seconds_in_wait >= 60 ORDER BY seconds_in_wait DESC`,
		Run: func(ctx context.Context, db *DB, c Check) (Status, string, []string, error) {
			rows, err := db.Query(ctx, c.SQL)
			if err != nil {
				return ERROR, "", nil, err
			}
			defer rows.Close()
			s := OK
			var det []string
			for rows.Next() {
				var sid, blk, secs int64
				var user, ev sql.NullString
				if err := rows.Scan(&sid, &blk, &user, &ev, &secs); err != nil {
					return ERROR, "", nil, db.redact(err)
				}
				ss := WARN
				if secs >= 300 {
					ss = CRIT
				}
				s = worst(s, ss)
				det = append(det, fmt.Sprintf("SID %d (%s) ← 블로커 SID %d, %s, %d초", sid, user.String, blk, ev.String, secs))
			}
			if err := rows.Err(); err != nil {
				return ERROR, "", nil, db.redact(err)
			}
			if len(det) == 0 {
				return OK, "60초 이상 대기 없음", nil, nil
			}
			return s, fmt.Sprintf("%d개 세션 대기 중", len(det)), det, nil
		}},
	{ID: "resource_limit", Title: "프로세스/세션 한도",
		SQL: `SELECT resource_name, current_utilization, max_utilization, TRIM(limit_value) FROM v$resource_limit
 WHERE resource_name IN ('processes', 'sessions')`,
		Run: func(ctx context.Context, db *DB, c Check) (Status, string, []string, error) {
			rows, err := db.Query(ctx, c.SQL)
			if err != nil {
				return ERROR, "", nil, err
			}
			defer rows.Close()
			s := OK
			var parts []string
			for rows.Next() {
				var name, lim string
				var cur, mx float64
				if err := rows.Scan(&name, &cur, &mx, &lim); err != nil {
					return ERROR, "", nil, db.redact(err)
				}
				var l float64
				if _, err := fmt.Sscanf(lim, "%f", &l); err != nil || l == 0 {
					parts = append(parts, fmt.Sprintf("%s %.0f/무제한", name, cur))
					continue
				}
				pct := cur / l * 100
				s = worst(s, pctStatus(pct, resWarn, resCrit))
				parts = append(parts, fmt.Sprintf("%s %.0f/%.0f (%.0f%%, 최대 %.0f)", name, cur, l, pct, mx))
			}
			if err := rows.Err(); err != nil {
				return ERROR, "", nil, db.redact(err)
			}
			return s, strings.Join(parts, ", "), nil, nil
		}},
	{ID: "scheduler_jobs", Title: "스케줄러 잡 실패(24시간)",
		SQL: `SELECT owner, job_name, COUNT(*) FROM dba_scheduler_job_run_details
 WHERE log_date > SYSTIMESTAMP - INTERVAL '1' DAY AND status <> 'SUCCEEDED'
 GROUP BY owner, job_name ORDER BY 3 DESC`,
		Run: listCheck(WARN, "실패한 잡 없음", "%s.%s %v회 실패"),
	},
	{ID: "accounts", Title: "계정 만료 임박/잠김",
		SQL: `SELECT username, account_status, NVL(TO_CHAR(expiry_date, 'YYYY-MM-DD'), '-') FROM dba_users
 WHERE oracle_maintained = 'N'
   AND (expiry_date < SYSDATE + 14 OR account_status LIKE '%LOCKED(TIMED)%')
 ORDER BY expiry_date`,
		Run: listCheck(WARN, "해당 없음", "%s %s (만료 %v)"),
	},
	{ID: "archivelog_rate", Title: "아카이브 로그 생성량(24시간)",
		SQL: `SELECT NVL(ROUND(SUM(blocks * block_size) / 1024 / 1024 / 1024, 2), 0), COUNT(*) FROM v$archived_log
 WHERE first_time > SYSDATE - 1 AND dest_id = 1`,
		Run: func(ctx context.Context, db *DB, c Check) (Status, string, []string, error) {
			var gb, n float64
			if err := db.QueryRow(ctx, c.SQL, []any{&gb, &n}); err != nil {
				return ERROR, "", nil, err
			}
			return INFO, fmt.Sprintf("%.2f GB, %d개 파일", gb, int(n)), nil, nil
		}},
}

// listCheck: 3개 컬럼 결과를 행마다 상세로 보여주고, 행이 있으면 st 상태.
func listCheck(st Status, okMsg, lineFmt string) func(context.Context, *DB, Check) (Status, string, []string, error) {
	return func(ctx context.Context, db *DB, c Check) (Status, string, []string, error) {
		rows, err := db.Query(ctx, c.SQL)
		if err != nil {
			return ERROR, "", nil, err
		}
		defer rows.Close()
		var det []string
		for rows.Next() {
			var a, b string
			var n any
			if err := rows.Scan(&a, &b, &n); err != nil {
				return ERROR, "", nil, db.redact(err)
			}
			det = append(det, fmt.Sprintf(lineFmt, a, b, n))
		}
		if err := rows.Err(); err != nil {
			return ERROR, "", nil, db.redact(err)
		}
		if len(det) == 0 {
			return OK, okMsg, nil, nil
		}
		return st, fmt.Sprintf("%d건", len(det)), det, nil
	}
}

func RunChecks(ctx context.Context, db *DB, profile string) Report {
	rep := Report{Profile: profile, Started: time.Now()}
	for _, c := range Checks {
		t0 := time.Now()
		cctx, cancel := context.WithTimeout(ctx, 60*time.Second)
		st, sum, det, err := c.Run(cctx, db, c)
		cancel()
		if err != nil {
			st, sum = ERROR, err.Error()
		}
		rep.Results = append(rep.Results, Result{ID: c.ID, Title: c.Title, Status: st, Summary: sum, Details: det,
			Elapsed: time.Since(t0).Round(time.Millisecond).String()})
		if c.ID == "database" && err == nil {
			rep.Database = sum
		}
	}
	return rep
}
