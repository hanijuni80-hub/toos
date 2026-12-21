"""CI 전용: Oracle Free 컨테이너에 점검 계정을 만들고 모든 DB 점검 항목을 실제로 실행한다.

패스워드는 CI 가 실행할 때마다 만든 임의 값을 표준입력으로 받는다(파일·인자에 남기지 않음).
"""
import sys

import oracledb

sys.path.insert(0, ".")
from oracheck import catalog, runner  # noqa: E402
from oracheck.profiles import Profile  # noqa: E402

import os  # noqa: E402

from oracheck import oraclient  # noqa: E402

sys_pw, mon_pw = sys.stdin.read().split()
want = os.environ.get("OC_CLIENT_MODE", "thin")
st = oraclient.ensure_mode(want)  # 첫 접속 전에 모드를 정해야 한다
print("client mode:", st)
assert st["mode"] == want, f"expected {want} mode, got {st}"
host, port, service = "localhost", 1521, "FREEPDB1"

admin = oracledb.connect(user="sys", password=sys_pw, host=host, port=port, service_name=service,
                         mode=oracledb.AUTH_MODE_SYSDBA)
cur = admin.cursor()
cur.execute("SELECT COUNT(*) FROM dba_users WHERE username = 'ORAMON'")
if cur.fetchone()[0]:
    cur.execute("DROP USER ORAMON CASCADE")
for stmt in catalog.grant_preview("ORAMON").splitlines():
    stmt = stmt.rstrip(";")
    if stmt.startswith("CREATE USER"):
        stmt = f'CREATE USER ORAMON IDENTIFIED BY "{mon_pw}"'
    cur.execute(stmt)
admin.commit()

p = Profile(name="CI", host=host, port=port, service=service, user="ORAMON")
ids = [i.id for i in catalog.ITEMS if i.kind == "db"]
rep = runner.run(p, ids, mon_pw, "")
print("instance:", rep.instance)
bad = 0
for r in rep.results:
    print(f"{r.id:18} {r.status:9} {r.summary[:100]}")
    for row in r.rows[:3]:
        print("      ", row)
    if r.status == runner.ERROR:
        bad += 1
assert rep.instance, "instance info empty"
sys.exit(1 if bad else 0)
