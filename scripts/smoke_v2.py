"""v0.2.0 端到端冒烟：加密库 → 建校 → 导入上期 → 选 .xls 检测 → 结果弹窗。"""
from __future__ import annotations

import os
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

TMP = Path(tempfile.mkdtemp(prefix="vcheck_smoke_"))
os.environ["VISIONCHECKER_HOME"] = str(TMP)

from PyQt6.QtCore import QTimer  # noqa: E402
from PyQt6.QtWidgets import QApplication  # noqa: E402

from visioncheck.db import Database  # noqa: E402
from visioncheck.io_loader import load_table  # noqa: E402
from visioncheck.repository import Repository  # noqa: E402
from visioncheck.security import Vault  # noqa: E402
from visioncheck.ui.main_window import MainWindow  # noqa: E402

app = QApplication(sys.argv)
app.setQuitOnLastWindowClosed(False)
OUT = ROOT / "preview"


def start() -> None:
    vault = Vault(TMP)
    key, _ = vault.create("password123")
    database = Database(TMP / "vision.db", key)
    repo = Repository(database)
    school_id = repo.add_school("第一中学", "初中")
    repo.import_term(
        school_id, "2025-2026 下学期", "history.xlsx",
        load_table(ROOT / "tests" / "fixtures" / "history.xlsx"),
    )

    shutil.copy(ROOT / "tests" / "fixtures" / "normal.xls", TMP / "normal.xls")

    window = MainWindow(repo, school_id, "第一中学")
    window.show()
    window.cur_card.set_file(str(TMP / "normal.xls"))
    window.hist_card.combo.setCurrentIndex(1)   # 数据库中的上一学期
    app._w = window  # 防止被回收

    QTimer.singleShot(700, lambda: begin(window))


def begin(window: MainWindow) -> None:
    print("term:", window.term_combo.currentText())
    print("hist:", window.hist_card.combo.currentText())
    window._start()
    QTimer.singleShot(1200, lambda: wait_done(window))


def wait_done(window: MainWindow) -> None:
    if window._overlay is None:
        QTimer.singleShot(250, lambda: wait_done(window))
        return
    window.grab().save(str(OUT / "v2_done.png"))
    print("status:", window.status.text())
    print("terms:", [t["label"] for t in window.repo.list_terms(window.school_id)])
    print("counts:", getattr(window._overlay, "_outcome", None).counts if hasattr(window._overlay, "_outcome") else "n/a")
    QTimer.singleShot(300, app.quit)


QTimer.singleShot(300, start)
QTimer.singleShot(25000, app.quit)
sys.exit(app.exec())
