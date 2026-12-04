import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = Path(__file__).resolve().parent / "fixtures"

sys.path.insert(0, str(ROOT / "src"))


def pytest_sessionstart(session):  # noqa: ARG001
    if not (FIXTURES / "normal.xlsx").exists():
        subprocess.run(
            [sys.executable, str(Path(__file__).resolve().parent / "make_fixtures.py")],
            check=True,
        )
