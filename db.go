package main

import (
	"context"
	"database/sql"
	"errors"
	"net/url"
	"strings"

	go_ora "github.com/sijms/go-ora/v2"
)

// DB 는 읽기 전용 점검용 연결이다. 외부에는 Query 계열만 노출한다(Exec 없음).
type DB struct {
	db      *sql.DB
	secrets []string // 오류 메시지 마스킹 대상
}

func buildOptions(p Profile) map[string]string {
	o := map[string]string{
		"PROGRAM":         "oratool",
		"CONNECT TIMEOUT": "15",
	}
	if p.SSL {
		o["SSL"] = "enable"
		o["SSL VERIFY"] = "true"
	}
	if p.Wallet != "" {
		o["WALLET"] = p.Wallet
	}
	if p.Encryption != "" {
		o["ENCRYPTION"] = strings.ToUpper(p.Encryption)
		o["DATA INTEGRITY"] = strings.ToUpper(p.Encryption)
	}
	return o
}

func Open(ctx context.Context, p Profile, pw []byte) (*DB, error) {
	// 주의: go-ora 는 문자열 URL 로 자격증명을 받으므로 메모리상 문자열은 지울 수 없다.
	// 이 문자열은 어디에도 출력/기록하지 않으며, 오류 메시지에서 마스킹한다.
	connStr := go_ora.BuildUrl(p.Host, p.Port, p.Service, p.User, string(pw), buildOptions(p))
	d := &DB{secrets: []string{string(pw), url.QueryEscape(string(pw)), url.PathEscape(string(pw)), connStr}}
	db, err := sql.Open("oracle", connStr)
	if err != nil {
		return nil, d.redact(err)
	}
	db.SetMaxOpenConns(2)
	db.SetMaxIdleConns(1)
	if err := db.PingContext(ctx); err != nil {
		db.Close()
		return nil, d.redact(err)
	}
	d.db = db
	return d, nil
}

func (d *DB) Close() error {
	if d.db == nil {
		return nil
	}
	return d.db.Close()
}

func (d *DB) redact(err error) error {
	if err == nil {
		return nil
	}
	return errors.New(redactString(err.Error(), d.secrets))
}

func redactString(msg string, secrets []string) string {
	for _, s := range secrets {
		if len(s) >= 1 {
			msg = strings.ReplaceAll(msg, s, "****")
		}
	}
	return msg
}

// Query 는 고정된 읽기 전용 SQL 만 허용한다.
func (d *DB) Query(ctx context.Context, q string, args ...any) (*sql.Rows, error) {
	if !isReadOnlySQL(q) {
		return nil, errors.New("읽기 전용 SELECT 문만 허용됩니다")
	}
	rows, err := d.db.QueryContext(ctx, q, args...)
	return rows, d.redact(err)
}

func (d *DB) QueryRow(ctx context.Context, q string, dest []any, args ...any) error {
	rows, err := d.Query(ctx, q, args...)
	if err != nil {
		return err
	}
	defer rows.Close()
	if !rows.Next() {
		if err := rows.Err(); err != nil {
			return d.redact(err)
		}
		return sql.ErrNoRows
	}
	return d.redact(rows.Scan(dest...))
}

func isReadOnlySQL(q string) bool {
	s := strings.ToUpper(strings.TrimSpace(q))
	if !(strings.HasPrefix(s, "SELECT") || strings.HasPrefix(s, "WITH")) {
		return false
	}
	if strings.Contains(s, ";") || strings.Contains(s, "FOR UPDATE") {
		return false
	}
	return true
}
