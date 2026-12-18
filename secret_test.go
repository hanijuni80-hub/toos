package main

import (
	"bytes"
	"errors"
	"reflect"
	"strings"
	"testing"
)

func TestVaultSealOpen(t *testing.T) {
	m := []byte("master-pw")
	e, err := seal(m, []byte("db-secret"))
	if err != nil {
		t.Fatal(err)
	}
	if strings.Contains(e.Data, "db-secret") {
		t.Fatal("평문이 저장됨")
	}
	pt, err := open_(m, e)
	if err != nil || !bytes.Equal(pt, []byte("db-secret")) {
		t.Fatalf("복호화 실패: %v", err)
	}
	if _, err := open_([]byte("wrong"), e); err == nil {
		t.Fatal("틀린 마스터 패스워드로 열림")
	}
}

func TestRedact(t *testing.T) {
	d := &DB{secrets: []string{"p@ss w0rd", "p%40ss+w0rd"}}
	err := d.redact(errors.New("login failed oracle://u:p%40ss+w0rd@h/s (p@ss w0rd)"))
	if strings.Contains(err.Error(), "w0rd") {
		t.Fatalf("마스킹 실패: %s", err)
	}
}

func TestProfileJSONHasNoPassword(t *testing.T) {
	p := Profile{Name: "a", Host: "h", Port: 1521, Service: "s", User: "u"}
	if err := p.Validate(); err != nil {
		t.Fatal(err)
	}
	// Profile 구조체에 패스워드 필드가 생기면 실패하도록 필드명 검사
	b := strings.ToLower(strings.Join(profileFieldNames(), ","))
	if strings.Contains(b, "pass") || strings.Contains(b, "pw") {
		t.Fatal("Profile 에 패스워드 필드 금지")
	}
}

func profileFieldNames() []string {
	var out []string
	rt := reflectTypeOfProfile()
	for i := 0; i < rt.NumField(); i++ {
		out = append(out, rt.Field(i).Name)
	}
	return out
}

func reflectTypeOfProfile() reflect.Type { return reflect.TypeOf(Profile{}) }
