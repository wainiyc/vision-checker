"""界面预览脚本（开发用）：渲染主窗口与结果弹窗，保存 PNG 供检查。"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from PyQt6.QtCore import QTimer  # noqa: E402
from PyQt6.QtWidgets import QApplication  # noqa: E402

from visioncheck.pipeline import run_check  # noqa: E402
from visioncheck.ui.main_window import MainWindow  # noqa: E402
from visioncheck.ui.widgets import ResultOverlay  # noqa: E402

OUT = ROOT / "preview"


def main() -> int:
    OUT.mkdir(exist_ok=True)
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()

    def shot_main():
        window.grab().save(str(OUT / "main.png"))
        outcome = run_check(
            ROOT / "tests" / "fixtures" / "normal.xlsx",
            ROOT / "tests" / "fixtures" / "history.xlsx",
            out_dir=OUT,
        )
        overlay = ResultOverlay(window, outcome, window)
        window._overlay = overlay
        overlay.show()
        overlay.raise_()
        QTimer.singleShot(400, lambda: shot_dialog(overlay))

    def shot_dialog(overlay):
        overlay.grab().save(str(OUT / "dialog.png"))
        window.grab().save(str(OUT / "main_with_dialog.png"))
        app.quit()

    QTimer.singleShot(700, shot_main)
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
