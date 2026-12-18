// oratool: Oracle 모니터링 / 성능분석 / 일일점검 단일 실행파일 도구 (프로토타입)
package main

import (
	"context"
	"errors"
	"flag"
	"fmt"
	"os"
	"os/signal"
	"strings"
	"time"
)

var version = "0.1.0-proto"

const usage = `oratool %s - Oracle 점검 도구 (읽기 전용)

사용법:
  oratool profile add    -name N -host H [-port 1521] -service S -user U [-ssl] [-wallet DIR]
  oratool profile list
  oratool profile remove -name N
  oratool profile passwd -name N          패스워드 변경 (프롬프트 입력)
  oratool check   -name N [-format text|json|html] [-out FILE]   일일점검
  (볼트 사용 시 check/monitor/perf 에 -password-stdin 을 주면 마스터 패스워드를 표준입력에서 읽음)
  oratool monitor -name N [-interval 5s] [-count 0]              실시간 모니터링
  oratool perf    -name N [-top 10] [-by elapsed|cpu|gets|reads] 성능분석 (Top SQL)
  oratool grants  [-user ORAMON]           최소권한 계정 생성 SQL 출력

보안 원칙:
  * 패스워드는 명령행 인자/환경변수/설정파일로 받지 않습니다. 프롬프트(에코 없음) 또는
    표준입력(-password-stdin)으로만 받고, OS 보안 저장소(Windows 자격 증명 관리자,
    macOS 키체인, Linux Secret Service)나 암호화 볼트에만 저장합니다.
  * 모든 쿼리는 코드에 고정된 SELECT 문이며 사용자 입력 SQL은 실행하지 않습니다.

종료코드: 0=정상 1=경고 2=위험 3=실행오류
`

func main() {
	if len(os.Args) < 2 {
		fmt.Fprintf(os.Stderr, usage, version)
		os.Exit(3)
	}
	ctx, stop := signal.NotifyContext(context.Background(), os.Interrupt)
	defer stop()

	var code int
	var err error
	switch os.Args[1] {
	case "profile":
		err = cmdProfile(os.Args[2:])
	case "check":
		code, err = cmdCheck(ctx, os.Args[2:])
	case "monitor":
		err = cmdMonitor(ctx, os.Args[2:])
	case "perf":
		err = cmdPerf(ctx, os.Args[2:])
	case "grants":
		err = cmdGrants(os.Args[2:])
	case "version", "-v", "--version":
		fmt.Println(version)
	case "help", "-h", "--help":
		fmt.Printf(usage, version)
	default:
		err = fmt.Errorf("알 수 없는 명령: %s", os.Args[1])
	}
	if err != nil {
		if !errors.Is(err, flag.ErrHelp) {
			fmt.Fprintln(os.Stderr, "오류:", err)
		}
		os.Exit(3)
	}
	os.Exit(code)
}

func newFlags(name string) *flag.FlagSet {
	fs := flag.NewFlagSet(name, flag.ContinueOnError)
	return fs
}

func requireName(n string) error {
	if strings.TrimSpace(n) == "" {
		return errors.New("-name 이 필요합니다")
	}
	return nil
}

func cmdProfile(args []string) error {
	if len(args) < 1 {
		return errors.New("profile 하위 명령이 필요합니다 (add|list|remove|passwd)")
	}
	store, err := LoadProfiles()
	if err != nil {
		return err
	}
	switch args[0] {
	case "add":
		fs := newFlags("profile add")
		var p Profile
		var pwStdin bool
		fs.StringVar(&p.Name, "name", "", "프로필 이름")
		fs.StringVar(&p.Host, "host", "", "DB 호스트")
		fs.IntVar(&p.Port, "port", 1521, "리스너 포트")
		fs.StringVar(&p.Service, "service", "", "서비스명")
		fs.StringVar(&p.User, "user", "", "DB 계정 (최소권한 모니터링 계정 권장)")
		fs.BoolVar(&p.SSL, "ssl", false, "TCPS(TLS) 사용")
		fs.StringVar(&p.Wallet, "wallet", "", "TCPS 용 Oracle wallet 디렉터리")
		fs.StringVar(&p.Encryption, "nne", "", "Native Network Encryption: required|requested|accepted (비우면 서버 설정 따름)")
		fs.BoolVar(&pwStdin, "password-stdin", false, "패스워드를 표준입력 첫 줄에서 읽음 (자동화용)")
		if err := fs.Parse(args[1:]); err != nil {
			return err
		}
		UseStdin = pwStdin
		if err := p.Validate(); err != nil {
			return err
		}
		pw, err := ReadPassword(fmt.Sprintf("%s@%s 패스워드: ", p.User, p.Name), pwStdin, true)
		if err != nil {
			return err
		}
		defer wipe(pw)
		backend, err := SaveSecret(p.Name, pw)
		if err != nil {
			return err
		}
		p.SecretBackend = backend
		store.Put(p)
		if err := store.Save(); err != nil {
			return err
		}
		fmt.Printf("프로필 '%s' 저장 완료 (패스워드 저장소: %s)\n", p.Name, backend)
	case "passwd":
		fs := newFlags("profile passwd")
		name := fs.String("name", "", "프로필 이름")
		pwStdin := fs.Bool("password-stdin", false, "표준입력에서 읽음")
		if err := fs.Parse(args[1:]); err != nil {
			return err
		}
		UseStdin = *pwStdin
		p, ok := store.Get(*name)
		if !ok {
			return fmt.Errorf("프로필 없음: %s", *name)
		}
		pw, err := ReadPassword(fmt.Sprintf("%s@%s 새 패스워드: ", p.User, p.Name), *pwStdin, true)
		if err != nil {
			return err
		}
		defer wipe(pw)
		_ = DeleteSecret(p.Name, p.SecretBackend)
		backend, err := SaveSecret(p.Name, pw)
		if err != nil {
			return err
		}
		p.SecretBackend = backend
		store.Put(p)
		if err := store.Save(); err != nil {
			return err
		}
		fmt.Println("패스워드 변경 완료")
	case "list":
		for _, p := range store.List() {
			sec := "TCP"
			if p.SSL {
				sec = "TCPS"
			}
			fmt.Printf("%-16s %s@%s:%d/%s  [%s, 패스워드:%s]\n", p.Name, p.User, p.Host, p.Port, p.Service, sec, p.SecretBackend)
		}
	case "remove":
		fs := newFlags("profile remove")
		name := fs.String("name", "", "프로필 이름")
		if err := fs.Parse(args[1:]); err != nil {
			return err
		}
		p, ok := store.Get(*name)
		if !ok {
			return fmt.Errorf("프로필 없음: %s", *name)
		}
		_ = DeleteSecret(p.Name, p.SecretBackend)
		store.Delete(p.Name)
		if err := store.Save(); err != nil {
			return err
		}
		fmt.Println("삭제 완료")
	default:
		return fmt.Errorf("알 수 없는 profile 하위 명령: %s", args[0])
	}
	return nil
}

func openByName(ctx context.Context, name string) (*DB, error) {
	if err := requireName(name); err != nil {
		return nil, err
	}
	store, err := LoadProfiles()
	if err != nil {
		return nil, err
	}
	p, ok := store.Get(name)
	if !ok {
		return nil, fmt.Errorf("프로필 없음: %s (oratool profile add 로 먼저 등록)", name)
	}
	pw, err := LoadSecret(p.Name, p.SecretBackend)
	if err != nil {
		return nil, err
	}
	defer wipe(pw)
	cctx, cancel := context.WithTimeout(ctx, 20*time.Second)
	defer cancel()
	return Open(cctx, p, pw)
}

func cmdCheck(ctx context.Context, args []string) (int, error) {
	fs := newFlags("check")
	name := fs.String("name", "", "프로필 이름")
	fs.BoolVar(&UseStdin, "password-stdin", false, "볼트 마스터 패스워드를 표준입력에서 읽음 (자동화용)")
	format := fs.String("format", "text", "text|json|html")
	out := fs.String("out", "", "결과 파일 (기본: 표준출력)")
	if err := fs.Parse(args); err != nil {
		return 3, err
	}
	db, err := openByName(ctx, *name)
	if err != nil {
		return 3, err
	}
	defer db.Close()
	rep := RunChecks(ctx, db, *name)
	w := os.Stdout
	if *out != "" {
		f, err := os.OpenFile(*out, os.O_CREATE|os.O_WRONLY|os.O_TRUNC, 0o600)
		if err != nil {
			return 3, err
		}
		defer f.Close()
		w = f
	}
	if err := WriteReport(w, rep, *format); err != nil {
		return 3, err
	}
	return rep.ExitCode(), nil
}

func cmdMonitor(ctx context.Context, args []string) error {
	fs := newFlags("monitor")
	name := fs.String("name", "", "프로필 이름")
	fs.BoolVar(&UseStdin, "password-stdin", false, "볼트 마스터 패스워드를 표준입력에서 읽음 (자동화용)")
	interval := fs.Duration("interval", 5*time.Second, "갱신 주기")
	count := fs.Int("count", 0, "반복 횟수 (0=무한, Ctrl+C 종료)")
	if err := fs.Parse(args); err != nil {
		return err
	}
	if *interval < time.Second {
		*interval = time.Second
	}
	db, err := openByName(ctx, *name)
	if err != nil {
		return err
	}
	defer db.Close()
	return RunMonitor(ctx, db, *interval, *count, os.Stdout)
}

func cmdPerf(ctx context.Context, args []string) error {
	fs := newFlags("perf")
	name := fs.String("name", "", "프로필 이름")
	fs.BoolVar(&UseStdin, "password-stdin", false, "볼트 마스터 패스워드를 표준입력에서 읽음 (자동화용)")
	top := fs.Int("top", 10, "상위 N 개")
	by := fs.String("by", "elapsed", "elapsed|cpu|gets|reads|execs")
	if err := fs.Parse(args); err != nil {
		return err
	}
	db, err := openByName(ctx, *name)
	if err != nil {
		return err
	}
	defer db.Close()
	return RunTopSQL(ctx, db, *by, *top, os.Stdout)
}

func cmdGrants(args []string) error {
	fs := newFlags("grants")
	user := fs.String("user", "ORAMON", "모니터링 계정명")
	if err := fs.Parse(args); err != nil {
		return err
	}
	fmt.Print(GrantScript(*user))
	return nil
}
