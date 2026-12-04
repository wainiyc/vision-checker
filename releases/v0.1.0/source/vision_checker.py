"""视力数据体检助手 V3.0 —— 程序入口。

开发时直接 `python vision_checker.py`；打包后双击 exe 运行。
"""
from __future__ import annotations

import sys
from pathlib import Path

if __package__ in (None, ""):
    _SRC = Path(__file__).resolve().parent / "src"
    if str(_SRC) not in sys.path:
        sys.path.insert(0, str(_SRC))

from PyQt6.QtGui import QFont  # noqa: E402
from PyQt6.QtWidgets import QApplication  # noqa: E402

from visioncheck.config import APP_NAME, APP_TITLE  # noqa: E402
from visioncheck.ui.main_window import MainWindow  # noqa: E402


def _selftest() -> int:
    """打包自检：生成一张临时表跑完整流程，返回 0 表示通过。

    用法：vision_checker_v3.exe --selftest
    """
    import tempfile

    try:
        from openpyxl import Workbook

        from visioncheck.pipeline import run_check

        tmp = Path(tempfile.mkdtemp(prefix="vcheck_"))
        wb = Workbook()
        ws = wb.active
        ws.append([
            "学籍号", "姓名", "性别", "出生日期", "左眼裸眼视力", "右眼裸眼视力",
            "左眼球镜S", "左眼柱镜C", "左眼轴位A", "右眼球镜S", "右眼柱镜C", "右眼轴位A", "OK镜",
        ])
        ws.append(["T001", "测试", "男", "2010-01-01", 4.8, 4.9, -1.00, -0.50, 10, -0.75, -0.25, 175, "否"])
        source = tmp / "selftest.xlsx"
        wb.save(source)

        outcome = run_check(source, out_dir=tmp)
        if not outcome.report_path.exists():
            return 3
        return 0 if outcome.counts["P0"] == 0 else 2
    except Exception:
        return 1


def main() -> int:
    if "--selftest" in sys.argv:
        return _selftest()

    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setApplicationDisplayName(APP_TITLE)
    app.setFont(QFont("Microsoft YaHei UI", 10))

    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
