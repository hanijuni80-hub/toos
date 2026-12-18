package main

import (
	"context"
	"database/sql"
	"fmt"
	"io"
	"strings"
	"time"
)

const sqlSysMetric = `SELECT metric_name, ROUND(value, 1) FROM v$sysmetric
 WHERE group_id = 2 AND metric_name IN (
   'Host CPU Utilization (%)', 'Average Active Sessions', 'Database CPU Time Ratio',
   'Executions Per Sec', 'User Transaction Per Sec', 'Physical Reads Per Sec',
   'Redo Generated Per Sec', 'Logons Per Sec')
 ORDER BY metric_name`

const sqlActiveByEvent = `SELECT CASE WHEN state = 'WAITING' THEN event ELSE 'ON CPU' END,
       CASE WHEN state = 'WAITING' THEN wait_class ELSE 'CPU' END, COUNT(*)
  FROM v$session
 WHERE status = 'ACTIVE' AND type = 'USER' AND NOT (state = 'WAITING' AND wait_class = 'Idle')
 GROUP BY CASE WHEN state = 'WAITING' THEN event ELSE 'ON CPU' END,
          CASE WHEN state = 'WAITING' THEN wait_class ELSE 'CPU' END
 ORDER BY 3 DESC FETCH FIRST 8 ROWS ONLY`

const sqlTopSessions = `SELECT sid, NVL(username, '-'), NVL(sql_id, '-'),
       CASE WHEN state = 'WAITING' THEN event ELSE 'ON CPU' END, last_call_et
  FROM v$session
 WHERE status = 'ACTIVE' AND type = 'USER' AND NOT (state = 'WAITING' AND wait_class = 'Idle')
 ORDER BY last_call_et DESC FETCH FIRST 10 ROWS ONLY`

func RunMonitor(ctx context.Context, db *DB, interval time.Duration, count int, w io.Writer) error {
	t := time.NewTicker(interval)
	defer t.Stop()
	for i := 0; count == 0 || i < count; i++ {
		if err := monitorOnce(ctx, db, w); err != nil {
			return err
		}
		if count != 0 && i == count-1 {
			break
		}
		select {
		case <-ctx.Done():
			return nil
		case <-t.C:
		}
	}
	return nil
}

func monitorOnce(ctx context.Context, db *DB, w io.Writer) error {
	qctx, cancel := context.WithTimeout(ctx, 30*time.Second)
	defer cancel()
	var b strings.Builder
	fmt.Fprintf(&b, "\x1b[H\x1b[2J== oratool monitor  %s  (Ctrl+C 종료) ==\n\n", time.Now().Format("15:04:05"))

	rows, err := db.Query(qctx, sqlSysMetric)
	if err != nil {
		return err
	}
	fmt.Fprintln(&b, "[시스템 지표 - 최근 60초]")
	for rows.Next() {
		var n string
		var v float64
		if err := rows.Scan(&n, &v); err != nil {
			rows.Close()
			return db.redact(err)
		}
		fmt.Fprintf(&b, "  %-28s %12.1f\n", n, v)
	}
	rows.Close()

	rows, err = db.Query(qctx, sqlActiveByEvent)
	if err != nil {
		return err
	}
	fmt.Fprintln(&b, "\n[활성 세션 - 대기 이벤트별]")
	for rows.Next() {
		var ev, wc string
		var n int
		if err := rows.Scan(&ev, &wc, &n); err != nil {
			rows.Close()
			return db.redact(err)
		}
		fmt.Fprintf(&b, "  %3d  %-14s %s\n", n, wc, ev)
	}
	rows.Close()

	rows, err = db.Query(qctx, sqlTopSessions)
	if err != nil {
		return err
	}
	fmt.Fprintln(&b, "\n[오래 실행 중인 활성 세션]")
	fmt.Fprintf(&b, "  %-7s %-14s %-14s %-8s %s\n", "SID", "USER", "SQL_ID", "초", "이벤트")
	for rows.Next() {
		var sid, et int64
		var u, sqlID string
		var ev sql.NullString
		if err := rows.Scan(&sid, &u, &sqlID, &ev, &et); err != nil {
			rows.Close()
			return db.redact(err)
		}
		fmt.Fprintf(&b, "  %-7d %-14s %-14s %-8d %s\n", sid, u, sqlID, et, ev.String)
	}
	rows.Close()
	_, err = io.WriteString(w, b.String())
	return err
}
