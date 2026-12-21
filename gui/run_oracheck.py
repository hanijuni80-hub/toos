"""PyInstaller 진입점. 개발 중에는 `python run_oracheck.py` 로 실행."""
from oracheck.app import main

if __name__ == "__main__":
    raise SystemExit(main())
