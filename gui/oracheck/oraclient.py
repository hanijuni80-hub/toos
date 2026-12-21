"""Oracle Client 사용 여부 결정.

- python-oracledb thin 모드: 설치 없이 접속, Oracle 12.1 이상만 가능.
- thick 모드: PC 에 설치된 Oracle Client(oci.dll) 를 써서 11g 등 오래된 DB 도 접속.
모드는 프로그램이 처음 DB 에 접속하기 전에 한 번만 정할 수 있다(python-oracledb 제약).
설정 "client_mode": auto(기본, Client 가 있으면 thick) | thick | thin
"""
import os
import sys
import threading
from pathlib import Path

LIB = "oci.dll" if sys.platform == "win32" else "libclntsh.so"
_lock = threading.Lock()
SETTING = "auto"  # 앱이 시작할 때 저장된 설정으로 바꾼다
_state = {"decided": False, "mode": "thin", "lib_dir": "", "error": "", "client_version": ""}


def find_client() -> str:
    """oci.dll 이 있는 폴더를 찾는다. PATH 순서를 따르고, ORACLE_HOME 도 본다."""
    dirs = []
    for env in ("OCI_LIB_DIR",):
        if os.environ.get(env):
            dirs.append(os.environ[env])
    dirs += os.environ.get("PATH", "").split(os.pathsep)
    if os.environ.get("ORACLE_HOME"):
        home = os.environ["ORACLE_HOME"]
        dirs += [home, os.path.join(home, "bin"), os.path.join(home, "lib")]
    if sys.platform != "win32" and os.environ.get("LD_LIBRARY_PATH"):
        dirs += os.environ["LD_LIBRARY_PATH"].split(os.pathsep)
    for d in dirs:
        d = d.strip().strip('"')
        if d and (Path(d) / LIB).is_file():
            return str(Path(d))
    return ""


def ensure_mode(setting: str = "") -> dict:
    """첫 접속 전에 호출. 결과 상태를 돌려준다."""
    setting = setting or SETTING
    with _lock:
        if _state["decided"]:
            return dict(_state)
        _state["decided"] = True
        if setting == "thin":
            return dict(_state)
        lib = find_client()
        if not lib:
            if setting == "thick":
                _state["error"] = f"{LIB} 를 찾지 못해 기본 방식(12c 이상 전용)으로 접속합니다."
            return dict(_state)
        try:
            import oracledb
            oracledb.init_oracle_client(lib_dir=lib if sys.platform == "win32" else None)
            v = oracledb.clientversion()
            _state.update(mode="thick", lib_dir=lib, client_version=".".join(map(str, v[:2])))
        except Exception as e:  # 32/64비트가 다르거나 손상된 Client
            _state["error"] = "Oracle Client 를 쓸 수 없어 기본 방식으로 접속합니다: " + " ".join(str(e).split())[:200]
        return dict(_state)


def state() -> dict:
    return dict(_state)


def describe(setting: str = "") -> str:
    """접속 관리 화면에 보여줄 한 줄."""
    setting = setting or SETTING
    s = state()
    if s["decided"]:
        if s["mode"] == "thick":
            return f"Oracle Client {s['client_version']} 사용 중 ({s['lib_dir']}) · 11g 도 접속 가능"
        return (s["error"] + " " if s["error"] else "") + "기본 방식(설치 불필요) 사용 중 · Oracle 12.1 이상만 접속 가능"
    if setting == "thin":
        return "기본 방식(설치 불필요)으로 접속합니다 · Oracle 12.1 이상만 가능"
    lib = find_client()
    if lib:
        return f"설치된 Oracle Client 를 찾았습니다 ({lib}) · 이 Client 로 접속하며 11g 도 접속 가능"
    return f"설치된 Oracle Client({LIB}) 를 찾지 못했습니다 · 기본 방식으로 접속하며 Oracle 12.1 이상만 가능"
