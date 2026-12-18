# 단일 실행파일 크로스 빌드 (CGO 미사용 → Oracle Client/glibc 의존 없음)
VERSION ?= $(shell git describe --tags --always 2>/dev/null || echo dev)
LDFLAGS := -s -w -X main.version=$(VERSION)
TARGETS := windows/amd64 linux/amd64 linux/arm64 darwin/arm64 darwin/amd64

.PHONY: test dist
test:
	gofmt -l . | (! grep .)
	go vet ./...
	go test ./...

dist:
	@mkdir -p dist
	@for t in $(TARGETS); do \
	  os=$${t%/*}; arch=$${t#*/}; ext=; [ $$os = windows ] && ext=.exe; \
	  echo "build $$os/$$arch"; \
	  CGO_ENABLED=0 GOOS=$$os GOARCH=$$arch go build -trimpath -ldflags "$(LDFLAGS)" -o dist/oratool-$$os-$$arch$$ext . || exit 1; \
	done
	@cd dist && sha256sum oratool-* > SHA256SUMS && cat SHA256SUMS
