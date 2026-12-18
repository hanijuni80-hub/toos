package main

import (
	"bytes"
	"strings"
	"testing"
	"time"
)

func TestHTMLReportEscapes(t *testing.T) {
	r := Report{Profile: "p", Started: time.Now(), Results: []Result{{ID: "x", Title: "t", Status: WARN, Summary: "<script>alert(1)</script>"}}}
	var b bytes.Buffer
	if err := WriteReport(&b, r, "html"); err != nil {
		t.Fatal(err)
	}
	if strings.Contains(b.String(), "<script>alert") {
		t.Fatal("HTML 이스케이프 실패")
	}
	if r.ExitCode() != 1 {
		t.Fatal("WARN 은 종료코드 1")
	}
}
