"""界面冒烟测试（开发用）：模拟选文件 → 检测 → 截图，并验证错误弹窗。"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from PyQt6.QtCore import QTimer  # noqa: E402
from PyQt6.QtWidgets import QApplication  # noqa: E402

from visioncheck.ui.main_window import MainWindow  # noqa: E402

FIX = ROOT / "tests" / "fixtures"
OUT = ROOT / "preview"


def main() -> int:
    OUT.mkdir(exist_ok=True)
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    state = {"phase": "idle"}

    def start_normal():
        window.cur_card.set_file(str(FIX / "normal.xlsx"))
        window.hist_card.set_file(str(FIX / "history.xlsx"))
        window.grab().save(str(OUT / "main_selected.png"))
        window._start()
        state["phase"] = "normal"
        QTimer.singleShot(200, watch)

    def watch():
        if window._overlay is None:
            QTimer.singleShot(150, watch)
            return
        window.grab().save(str(OUT / "main_done.png"))
        print("NORMAL overlay shown, status:", window.status.text())
        if state["phase"] == "normal":
            state["phase"] = "error"
            window._overlay._dismiss()
            QTimer.singleShot(300, start_error)

    def start_error():
        broken = FIX / "broken.xlsx"
        broken.write_text("this is not an excel file", encoding="utf-8")
        window.cur_card.set_file(str(broken))
        window.hist_card._clear()
        window._start()
        QTimer.singleShot(300, watch_error)

    def watch_error():
        if window._overlay is None:
            QTimer.singleShot(150, watch_error)
            return
        window.grab().save(str(OUT / "main_error.png"))
        print("ERROR overlay shown, status:", window.status.text())
        QTimer.singleShot(200, app.quit)

    QTimer.singleShot(600, start_normal)
    QTimer.singleShot(15000, app.quit)
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
