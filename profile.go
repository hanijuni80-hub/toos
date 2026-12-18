package main

import (
	"encoding/json"
	"errors"
	"fmt"
	"os"
	"path/filepath"
	"regexp"
	"sort"
)

// Profile 은 접속 정보이며 패스워드는 절대 포함하지 않는다.
type Profile struct {
	Name          string `json:"name"`
	Host          string `json:"host"`
	Port          int    `json:"port"`
	Service       string `json:"service"`
	User          string `json:"user"`
	SSL           bool   `json:"ssl,omitempty"`
	Wallet        string `json:"wallet,omitempty"`
	Encryption    string `json:"nne,omitempty"`
	SecretBackend string `json:"secret_backend"` // keyring | vault
}

var nameRe = regexp.MustCompile(`^[A-Za-z0-9_.-]{1,64}$`)

func (p Profile) Validate() error {
	if !nameRe.MatchString(p.Name) {
		return errors.New("-name 은 영문/숫자/_.- 1~64자")
	}
	if p.Host == "" || p.Service == "" || p.User == "" {
		return errors.New("-host, -service, -user 는 필수입니다")
	}
	if p.Port <= 0 || p.Port > 65535 {
		return errors.New("-port 범위 오류")
	}
	switch p.Encryption {
	case "", "required", "requested", "accepted":
	default:
		return errors.New("-nne 는 required|requested|accepted 중 하나")
	}
	return nil
}

type ProfileStore struct {
	path     string
	Profiles map[string]Profile `json:"profiles"`
}

// ConfigDir: ORATOOL_HOME 이 있으면 사용(포터블 실행), 없으면 OS 사용자 설정 디렉터리.
func ConfigDir() (string, error) {
	if d := os.Getenv("ORATOOL_HOME"); d != "" {
		return d, nil
	}
	base, err := os.UserConfigDir()
	if err != nil {
		return "", err
	}
	return filepath.Join(base, "oratool"), nil
}

func LoadProfiles() (*ProfileStore, error) {
	dir, err := ConfigDir()
	if err != nil {
		return nil, err
	}
	s := &ProfileStore{path: filepath.Join(dir, "profiles.json"), Profiles: map[string]Profile{}}
	b, err := os.ReadFile(s.path)
	if errors.Is(err, os.ErrNotExist) {
		return s, nil
	}
	if err != nil {
		return nil, err
	}
	if err := json.Unmarshal(b, s); err != nil {
		return nil, fmt.Errorf("profiles.json 파싱 오류: %w", err)
	}
	if s.Profiles == nil {
		s.Profiles = map[string]Profile{}
	}
	return s, nil
}

func (s *ProfileStore) Save() error {
	if err := os.MkdirAll(filepath.Dir(s.path), 0o700); err != nil {
		return err
	}
	b, err := json.MarshalIndent(s, "", "  ")
	if err != nil {
		return err
	}
	return writeFileAtomic(s.path, b)
}

func writeFileAtomic(path string, b []byte) error {
	tmp := path + ".tmp"
	if err := os.WriteFile(tmp, b, 0o600); err != nil {
		return err
	}
	return os.Rename(tmp, path)
}

func (s *ProfileStore) Get(n string) (Profile, bool) { p, ok := s.Profiles[n]; return p, ok }
func (s *ProfileStore) Put(p Profile)                { s.Profiles[p.Name] = p }
func (s *ProfileStore) Delete(n string)              { delete(s.Profiles, n) }
func (s *ProfileStore) List() []Profile {
	out := make([]Profile, 0, len(s.Profiles))
	for _, p := range s.Profiles {
		out = append(out, p)
	}
	sort.Slice(out, func(i, j int) bool { return out[i].Name < out[j].Name })
	return out
}
