"""접속 프로필 저장.

- 프로필(호스트·포트·계정 등)은 %APPDATA%\\OraCheck\\profiles.json 에 저장한다. 패스워드 필드는 없다.
- 패스워드는 Windows 자격 증명 관리자(keyring)에만 저장한다. 쓸 수 없으면 프로그램이 켜져 있는 동안만 메모리에 둔다.
"""
import json
import os
import sys
from dataclasses import asdict, dataclass, field, fields
from pathlib import Path

SERVICE = "OraCheck"
DEMO_NAME = "DEMO"


@dataclass
class Profile:
    name: str
    env: str = "운영"
    host: str = ""
    port: int = 1521
    service: str = ""
    user: str = "ORAMON"
    protocol: str = "tcp"       # tcp | tcps
    customer: str = ""          # 보고서 Customer Name
    ssh_enabled: bool = False
    ssh_host: str = ""          # 비우면 DB 호스트
    ssh_port: int = 22
    ssh_user: str = "oracle"
    ssh_auth: str = "password"  # password | key
    ssh_key_path: str = ""
    export_log_dir: str = ""    # Export 백업 로그 폴더
    demo: bool = False

    @property
    def ssh_target(self) -> str:
        return self.ssh_host or self.host


def config_dir() -> Path:
    base = os.environ.get("APPDATA") if sys.platform == "win32" else os.path.expanduser("~/.config")
    d = Path(base or ".") / "OraCheck"
    d.mkdir(parents=True, exist_ok=True)
    return d


def demo_profile() -> Profile:
    return Profile(name=DEMO_NAME, env="예시", host="demo-db01", service="DEMODB", customer="DEMO Hospital",
                   ssh_enabled=True, export_log_dir="/backup/export", demo=True)


class Store:
    def __init__(self):
        self.path = config_dir() / "profiles.json"
        self.profiles: list[Profile] = []
        self.settings: dict = {}
        self._mem_secrets: dict[str, str] = {}
        self.load()

    def load(self):
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            data = {}
        known = {f.name for f in fields(Profile)}
        self.profiles = [Profile(**{k: v for k, v in p.items() if k in known}) for p in data.get("profiles", [])]
        self.settings = data.get("settings", {})
        if not any(p.demo for p in self.profiles):
            self.profiles.insert(0, demo_profile())

    def save(self):
        data = {"profiles": [asdict(p) for p in self.profiles if not p.demo], "settings": self.settings}
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(tmp, self.path)

    def get(self, name: str) -> Profile | None:
        return next((p for p in self.profiles if p.name == name), None)

    def put(self, p: Profile):
        self.profiles = [x for x in self.profiles if x.name != p.name] + [p]
        self.save()

    # ── 비밀 (DB 패스워드: "<이름>/db", SSH 패스워드: "<이름>/ssh") ──
    def set_secret(self, key: str, value: str) -> str:
        """저장한 곳을 돌려준다: "credman" 또는 "memory"."""
        if not value:
            return ""
        try:
            import keyring
            keyring.set_password(SERVICE, key, value)
            self._mem_secrets.pop(key, None)
            return "credman"
        except Exception:
            self._mem_secrets[key] = value
            return "memory"

    def get_secret(self, key: str) -> str:
        if key in self._mem_secrets:
            return self._mem_secrets[key]
        try:
            import keyring
            return keyring.get_password(SERVICE, key) or ""
        except Exception:
            return ""
