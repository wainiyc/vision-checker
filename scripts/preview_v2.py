"""v0.2.0 界面预览：登录、恢复码、学校列表、主窗口。"""
from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

TMP = Path(tempfile.mkdtemp(prefix="vcheck_preview_"))
os.environ["VISIONCHECKER_HOME"] = str(TMP)

from PyQt6.QtCore import QTimer  # noqa: E402
from PyQt6.QtWidgets import QApplication  # noqa: E402

from visioncheck.db import Database  # noqa: E402
from visioncheck.io_loader import load_table  # noqa: E402
from visioncheck.repository import Repository  # noqa: E402
from visioncheck.security import Vault  # noqa: E402
from visioncheck.ui.login_window import LoginWindow, RecoveryDialog  # noqa: E402
from visioncheck.ui.main_window import MainWindow  # noqa: E402
from visioncheck.ui.school_window import SchoolWindow  # noqa: E402

OUT = ROOT / "preview"
OUT.mkdir(exist_ok=True)

app = QApplication(sys.argv)
app.setQuitOnLastWindowClosed(False)
state: dict = {}


def shoot(widget, name: str) -> None:
    widget.grab().save(str(OUT / name))


def step_login() -> None:
    state["login"] = LoginWindow(TMP)
    state["login"].show()
    QTimer.singleShot(600, step_code)


def step_code() -> None:
    shoot(state["login"], "v2_login_setup.png")
    dialog = RecoveryDialog("123456789012345678901234", state["login"])
    state["dialog"] = dialog
    dialog.show()
    QTimer.singleShot(450, step_recovery)


def step_recovery() -> None:
    shoot(state["dialog"], "v2_recovery.png")
    state["dialog"].close()
    state["login"].close()

    vault = Vault(TMP)
    key, _ = vault.create("password123")

    login2 = LoginWindow(TMP)
    state["login2"] = login2
    login2.show()
    QTimer.singleShot(500, lambda: step_login_mode(key))


def step_login_mode(key: str) -> None:
    shoot(state["login2"], "v2_login.png")
    state["login2"].close()

    state["db"] = Database(TMP / "vision.db", key)
    state["repo"] = Repository(state["db"])
    schools = SchoolWindow(state["repo"])
    state["schools"] = schools
    schools.show()
    QTimer.singleShot(500, step_schools_empty)


def step_schools_empty() -> None:
    shoot(state["schools"], "v2_schools_empty.png")
    repo: Repository = state["repo"]
    repo.add_school("第一中学", "初中", "2026 年秋季启用")
    repo.add_school("实验小学", "小学", "")
    repo.add_school("第三高级中学", "高中", "")
    state["schools"].refresh()
    QTimer.singleShot(450, step_schools)


def step_schools() -> None:
    shoot(state["schools"], "v2_schools.png")
    repo: Repository = state["repo"]
    school_id = repo.list_schools()[0]["id"]
    repo.import_term(
        school_id, "2025-2026 下学期", "history.xlsx",
        load_table(ROOT / "tests" / "fixtures" / "history.xlsx"),
    )
    main = MainWindow(repo, school_id, "第一中学")
    state["main"] = main
    main.show()
    state["schools"].hide()
    QTimer.singleShot(700, step_main)


def step_main() -> None:
    shoot(state["main"], "v2_main.png")
    state["main"].reload_terms()
    QTimer.singleShot(300, lambda: (shoot(state["main"], "v2_main_terms.png"), app.quit()))


QTimer.singleShot(300, step_login)
QTimer.singleShot(20000, app.quit)
sys.exit(app.exec())
