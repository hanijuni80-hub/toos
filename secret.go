package main

import (
	"bufio"
	"crypto/aes"
	"crypto/cipher"
	"crypto/rand"
	"encoding/base64"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"os"
	"path/filepath"

	"github.com/zalando/go-keyring"
	"golang.org/x/crypto/argon2"
	"golang.org/x/term"
)

const keyringService = "oratool"

// 패스워드/마스터 패스워드를 여러 줄 순서대로 읽을 수 있도록 표준입력 리더를 공유한다.
var stdinReader = bufio.NewReader(os.Stdin)

// UseStdin 이 true 면 볼트 마스터 패스워드도 표준입력에서 읽는다(자동화용).
var UseStdin bool

// ReadPassword 는 터미널 에코 없이 읽거나(-password-stdin 이면) 표준입력 첫 줄을 읽는다.
// 명령행 인자/환경변수로는 절대 받지 않는다.
func ReadPassword(prompt string, fromStdin, confirm bool) ([]byte, error) {
	if fromStdin {
		line, err := stdinReader.ReadBytes('\n')
		if err != nil && !errors.Is(err, io.EOF) {
			return nil, err
		}
		for len(line) > 0 && (line[len(line)-1] == '\n' || line[len(line)-1] == '\r') {
			line = line[:len(line)-1]
		}
		if len(line) == 0 {
			return nil, errors.New("표준입력에서 패스워드를 읽지 못했습니다")
		}
		return line, nil
	}
	fd := int(os.Stdin.Fd())
	if !term.IsTerminal(fd) {
		return nil, errors.New("터미널이 아닙니다. 자동화 환경에서는 -password-stdin 을 사용하세요")
	}
	fmt.Fprint(os.Stderr, prompt)
	pw, err := term.ReadPassword(fd)
	fmt.Fprintln(os.Stderr)
	if err != nil {
		return nil, err
	}
	if len(pw) == 0 {
		return nil, errors.New("빈 패스워드")
	}
	if confirm {
		fmt.Fprint(os.Stderr, "다시 입력: ")
		pw2, err := term.ReadPassword(fd)
		fmt.Fprintln(os.Stderr)
		if err != nil {
			wipe(pw)
			return nil, err
		}
		same := string(pw) == string(pw2)
		wipe(pw2)
		if !same {
			wipe(pw)
			return nil, errors.New("두 입력이 다릅니다")
		}
	}
	return pw, nil
}

func wipe(b []byte) {
	for i := range b {
		b[i] = 0
	}
}

// SaveSecret: OS 키스토어 우선, 불가하면(예: 헤드리스 Linux) 암호화 볼트.
func SaveSecret(name string, pw []byte) (string, error) {
	if os.Getenv("ORATOOL_FORCE_VAULT") == "" {
		if err := keyring.Set(keyringService, name, string(pw)); err == nil {
			return "keyring", nil
		}
		fmt.Fprintln(os.Stderr, "OS 보안 저장소를 사용할 수 없어 암호화 볼트에 저장합니다.")
	}
	if err := vaultPut(name, pw); err != nil {
		return "", err
	}
	return "vault", nil
}

func LoadSecret(name, backend string) ([]byte, error) {
	switch backend {
	case "keyring":
		s, err := keyring.Get(keyringService, name)
		if err != nil {
			return nil, fmt.Errorf("OS 보안 저장소에서 패스워드를 읽지 못했습니다: %w", err)
		}
		return []byte(s), nil
	case "vault":
		return vaultGet(name)
	}
	return nil, fmt.Errorf("알 수 없는 저장소: %s", backend)
}

func DeleteSecret(name, backend string) error {
	if backend == "keyring" {
		return keyring.Delete(keyringService, name)
	}
	return vaultDelete(name)
}

// ---- 암호화 볼트: Argon2id(마스터 패스워드) + AES-256-GCM, 파일 권한 0600 ----

type vaultEntry struct {
	Salt  string `json:"salt"`
	Nonce string `json:"nonce"`
	Data  string `json:"data"`
}

type vaultFile struct {
	Version int                   `json:"v"`
	Entries map[string]vaultEntry `json:"entries"`
}

const (
	argonTime    = 3
	argonMemKiB  = 64 * 1024
	argonThreads = 4
)

func vaultPath() (string, error) {
	d, err := ConfigDir()
	if err != nil {
		return "", err
	}
	return filepath.Join(d, "vault.json"), nil
}

func loadVault() (*vaultFile, string, error) {
	p, err := vaultPath()
	if err != nil {
		return nil, "", err
	}
	v := &vaultFile{Version: 1, Entries: map[string]vaultEntry{}}
	b, err := os.ReadFile(p)
	if errors.Is(err, os.ErrNotExist) {
		return v, p, nil
	}
	if err != nil {
		return nil, "", err
	}
	if err := json.Unmarshal(b, v); err != nil {
		return nil, "", err
	}
	if v.Entries == nil {
		v.Entries = map[string]vaultEntry{}
	}
	return v, p, nil
}

func masterPassword(confirm bool) ([]byte, error) {
	return ReadPassword("볼트 마스터 패스워드: ", UseStdin, confirm && !UseStdin)
}

func deriveKey(master, salt []byte) []byte {
	return argon2.IDKey(master, salt, argonTime, argonMemKiB, argonThreads, 32)
}

func seal(master, plain []byte) (vaultEntry, error) {
	salt := make([]byte, 16)
	nonce := make([]byte, 12)
	if _, err := rand.Read(salt); err != nil {
		return vaultEntry{}, err
	}
	if _, err := rand.Read(nonce); err != nil {
		return vaultEntry{}, err
	}
	key := deriveKey(master, salt)
	defer wipe(key)
	blk, err := aes.NewCipher(key)
	if err != nil {
		return vaultEntry{}, err
	}
	gcm, err := cipher.NewGCM(blk)
	if err != nil {
		return vaultEntry{}, err
	}
	ct := gcm.Seal(nil, nonce, plain, nil)
	enc := base64.StdEncoding.EncodeToString
	return vaultEntry{Salt: enc(salt), Nonce: enc(nonce), Data: enc(ct)}, nil
}

func open_(master []byte, e vaultEntry) ([]byte, error) {
	dec := base64.StdEncoding.DecodeString
	salt, err1 := dec(e.Salt)
	nonce, err2 := dec(e.Nonce)
	ct, err3 := dec(e.Data)
	if err := errors.Join(err1, err2, err3); err != nil {
		return nil, errors.New("볼트 손상")
	}
	key := deriveKey(master, salt)
	defer wipe(key)
	blk, err := aes.NewCipher(key)
	if err != nil {
		return nil, err
	}
	gcm, err := cipher.NewGCM(blk)
	if err != nil {
		return nil, err
	}
	pt, err := gcm.Open(nil, nonce, ct, nil)
	if err != nil {
		return nil, errors.New("마스터 패스워드가 틀렸거나 볼트가 변조되었습니다")
	}
	return pt, nil
}

func vaultPut(name string, pw []byte) error {
	v, p, err := loadVault()
	if err != nil {
		return err
	}
	m, err := masterPassword(len(v.Entries) == 0)
	if err != nil {
		return err
	}
	defer wipe(m)
	e, err := seal(m, pw)
	if err != nil {
		return err
	}
	v.Entries[name] = e
	if err := os.MkdirAll(filepath.Dir(p), 0o700); err != nil {
		return err
	}
	b, _ := json.MarshalIndent(v, "", "  ")
	return writeFileAtomic(p, b)
}

func vaultGet(name string) ([]byte, error) {
	v, _, err := loadVault()
	if err != nil {
		return nil, err
	}
	e, ok := v.Entries[name]
	if !ok {
		return nil, fmt.Errorf("볼트에 '%s' 항목이 없습니다", name)
	}
	m, err := masterPassword(false)
	if err != nil {
		return nil, err
	}
	defer wipe(m)
	return open_(m, e)
}

func vaultDelete(name string) error {
	v, p, err := loadVault()
	if err != nil {
		return err
	}
	delete(v.Entries, name)
	b, _ := json.MarshalIndent(v, "", "  ")
	return writeFileAtomic(p, b)
}
