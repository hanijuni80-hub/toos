package main

import (
	"encoding/json"
	"fmt"
	"html/template"
	"io"
	"strings"
)

func WriteReport(w io.Writer, r Report, format string) error {
	switch format {
	case "json":
		enc := json.NewEncoder(w)
		enc.SetIndent("", "  ")
		return enc.Encode(r)
	case "html":
		return htmlTmpl.Execute(w, r)
	case "text":
		return writeText(w, r)
	}
	return fmt.Errorf("지원하지 않는 형식: %s", format)
}

func writeText(w io.Writer, r Report) error {
	fmt.Fprintf(w, "== Oracle 일일점검: %s (%s) ==\n", r.Profile, r.Started.Format("2006-01-02 15:04:05"))
	if r.Database != "" {
		fmt.Fprintf(w, "DB: %s\n", r.Database)
	}
	fmt.Fprintln(w, strings.Repeat("-", 72))
	cnt := map[Status]int{}
	for _, x := range r.Results {
		cnt[x.Status]++
		fmt.Fprintf(w, "[%-5s] %-24s %s\n", x.Status, x.Title, x.Summary)
		for _, d := range x.Details {
			fmt.Fprintf(w, "          - %s\n", d)
		}
	}
	fmt.Fprintln(w, strings.Repeat("-", 72))
	fmt.Fprintf(w, "요약: 정상 %d, 정보 %d, 경고 %d, 위험 %d, 오류 %d\n", cnt[OK], cnt[INFO], cnt[WARN], cnt[CRIT], cnt[ERROR])
	return nil
}

// html/template 이 자동 이스케이프하므로 DB에서 온 문자열(alert 메시지 등)로 인한 XSS가 없다.
var htmlTmpl = template.Must(template.New("r").Parse(`<!DOCTYPE html>
<html lang="ko"><head><meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">
<title>Oracle 일일점검 - {{.Profile}}</title>
<style>
body{font-family:system-ui,"Malgun Gothic",sans-serif;margin:24px;color:#1f2328}
h1{font-size:20px;margin:0 0 4px} .meta{color:#57606a;margin-bottom:16px}
table{border-collapse:collapse;width:100%} th,td{border-bottom:1px solid #d0d7de;padding:8px;text-align:left;vertical-align:top}
th{background:#f6f8fa} .s{font-weight:600;border-radius:4px;padding:2px 8px;display:inline-block;min-width:48px;text-align:center}
.OK{background:#dafbe1;color:#116329}.INFO{background:#ddf4ff;color:#0969da}.WARN{background:#fff8c5;color:#7d4e00}
.CRIT,.ERROR{background:#ffebe9;color:#a40e26} ul{margin:4px 0 0 16px;padding:0;color:#57606a}
</style></head><body>
<h1>Oracle 일일점검 · {{.Profile}}</h1>
<div class="meta">{{.Started.Format "2006-01-02 15:04:05"}} · {{.Database}}</div>
<table><tr><th>상태</th><th>항목</th><th>결과</th><th>소요</th></tr>
{{range .Results}}<tr><td><span class="s {{.Status}}">{{.Status}}</span></td><td>{{.Title}}</td>
<td>{{.Summary}}{{if .Details}}<ul>{{range .Details}}<li>{{.}}</li>{{end}}</ul>{{end}}</td><td>{{.Elapsed}}</td></tr>
{{end}}</table></body></html>
`))
