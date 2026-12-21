"""PyInstaller 진입점. 개발 중에는 `python run_oratool.py` 로 실행."""
from oratool_gui.app import main

if __name__ == "__main__":
    raise SystemExit(main())
