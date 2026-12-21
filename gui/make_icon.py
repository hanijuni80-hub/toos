"""빌드 때 exe 아이콘(OraCheck.ico)을 만든다. 화면 아이콘과 같은 그림을 쓴다."""
import sys

from PySide6.QtGui import QGuiApplication

from oracheck.icons import app_icon

app = QGuiApplication(sys.argv)
pm = app_icon().pixmap(256, 256)
if not pm.save("OraCheck.ico", "ICO"):
    raise SystemExit("아이콘 저장 실패")
print("OraCheck.ico")
