"""CI 전용: Oracle Free 컨테이너에 점검 계정을 만들고 모든 DB 점검 항목을 실제로 실행한다.

패스워드는 CI 가 실행할 때마다 만든 임의 값을 표준입력으로 받는다(파일·인자에 남기지 않음).
"""
import sys

import oracledb

sys.path.insert(0, ".")
from oracheck import catalog, runner  # noqa: E402
from oracheck.profiles import Profile  # noqa: E402

sys_pw, mon_pw = sys.stdin.read().split()
host, port, service = "localhost", 1521, "FREEPDB1"

admin = oracledb.connect(user="sys", password=sys_pw, host=host, port=port, service_name=service,
                         mode=oracledb.AUTH_MODE_SYSDBA)
cur = admin.cursor()
for stmt in catalog.grant_preview("ORAMON").splitlines():
    stmt = stmt.rstrip(";")
    if stmt.startswith("CREATE USER"):
        stmt = f'CREATE USER ORAMON IDENTIFIED BY "{mon_pw}"'
    cur.execute(stmt)
# 무효 객체·Literal SQL 이 결과를 내는지 보려고 일부러 만든다 (CI DB 에서만)
cur.execute("CREATE TABLE system.oc_t (id NUMBER)")
cur.execute("CREATE OR REPLACE VIEW system.oc_bad AS SELECT id FROM system.oc_t")
cur.execute("DROP TABLE system.oc_t")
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
