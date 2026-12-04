"""视力数据体检助手 V3.0 —— 程序入口。

启动流程：登录（首次设密码 + 恢复码）→ 学校列表 → 检测主窗口。
开发时 `python vision_checker.py`；打包后双击 exe 运行。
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

from visioncheck import db  # noqa: E402
from visioncheck.config import APP_NAME, APP_TITLE  # noqa: E402
from visioncheck.db import Database, DbError  # noqa: E402
from visioncheck.repository import Repository  # noqa: E402
from visioncheck.security import Vault  # noqa: E402
from visioncheck.ui.login_window import ChangePasswordDialog, LoginWindow  # noqa: E402
from visioncheck.ui.main_window import MainWindow  # noqa: E402
from visioncheck.ui.school_window import SchoolWindow  # noqa: E402


class AppController:
    """管理登录 → 学校列表 → 检测窗口的切换与数据库生命周期。"""

    def __init__(self, app: QApplication):
        self.app = app
        self.data_dir = db.data_dir()
        self.database: Database | None = None
        self.repo: Repository | None = None
        self.login: LoginWindow | None = None
        self.schools: SchoolWindow | None = None
        self.main: MainWindow | None = None

    # ------------------------------------------------------------ 登录
    def show_login(self) -> None:
        self.login = LoginWindow(self.data_dir)
        self.login.unlocked.connect(self._on_unlocked)
        self.login.show()
        self.login.raise_()

    def _on_unlocked(self, key: str) -> None:
        try:
            self.database = Database(db.db_path(), key)
        except DbError as exc:
            if self.login is not None:
                self.login.show_error(str(exc))
            return
        self.repo = Repository(self.database)
        self.show_schools()

    # ------------------------------------------------------------ 学校
    def show_schools(self) -> None:
        if self.repo is None:
            return
        if self.schools is None:
            self.schools = SchoolWindow(self.repo)
            self.schools.school_selected.connect(self._open_school)
            self.schools.locked.connect(self._lock)
            self.schools.change_password.connect(self._change_password)
        else:
            self.schools.refresh()

        self.schools.show()
        self.schools.raise_()

        if self.login is not None:
            self.login.close()
            self.login.deleteLater()
            self.login = None

    def _open_school(self, school_id: int, school_name: str) -> None:
        if self.repo is None:
            return
        self._close_main()
        self.main = MainWindow(self.repo, school_id, school_name)
        self.main.back_to_schools.connect(self._back_to_schools)
        self.main.show()
        if self.schools is not None:
            self.schools.hide()

    def _back_to_schools(self) -> None:
        if self.schools is not None:
            self.schools.refresh()
            self.schools.show()
            self.schools.raise_()
        self._close_main()

    def _close_main(self) -> None:
        if self.main is not None:
            self.main.close()
            self.main.deleteLater()
            self.main = None

    # ------------------------------------------------------------ 密码 / 锁定
    def _change_password(self) -> None:
        dialog = ChangePasswordDialog(Vault(self.data_dir), self.schools)
        dialog.exec()

    def _lock(self) -> None:
        self.show_login()
        self._close_main()
        if self.database is not None:
            self.database.close()
            self.database = None
        self.repo = None
        if self.schools is not None:
            self.schools.hide()
            self.schools.deleteLater()
            self.schools = None


def _selftest() -> int:
    """打包自检：建库 → 建校 → 导入 → 检测 → 出报告。返回 0 表示通过。"""
    import tempfile

    try:
        from openpyxl import Workbook

        from visioncheck.pipeline import run_check
        from visioncheck.repository import Repository
        from visioncheck.security import Vault

        tmp = Path(tempfile.mkdtemp(prefix="vcheck_"))
        vault = Vault(tmp)
        key, code = vault.create("selftest-password")
        if vault.unlock("selftest-password") != key:
            return 4
        if vault.unlock_with_recovery(code) != key:
            return 4

        database = Database(tmp / "v.db", key)
        repo = Repository(database)
        school_id = repo.add_school("自检学校")

        wb = Workbook()
        ws = wb.active
        ws.append([
            "学籍号", "姓名", "性别", "出生日期", "左眼裸眼视力", "右眼裸眼视力",
            "左眼球镜S", "左眼柱镜C", "左眼轴位A", "右眼球镜S", "右眼柱镜C", "右眼轴位A", "OK镜",
        ])
        ws.append(["T001", "测试", "男", "2010-01-01", 4.8, 4.9, -1.00, -0.50, 10, -0.75, -0.25, 175, "否"])
        source = tmp / "selftest.xlsx"
        wb.save(source)

        outcome = run_check(
            source, repo=repo, school_id=school_id,
            term_label="自检学期", out_dir=tmp,
        )
        counts = repo.school_counts(school_id)
        database.close()

        if not outcome.report_path.exists():
            return 3
        if counts["records"] != 1:
            return 5
        return 0 if outcome.counts["P0"] == 0 else 2
    except Exception:  # noqa: BLE001
        return 1


def main() -> int:
    if "--selftest" in sys.argv:
        return _selftest()

    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setApplicationDisplayName(APP_TITLE)
    app.setFont(QFont("Microsoft YaHei UI", 10))
    app.setQuitOnLastWindowClosed(True)

    controller = AppController(app)
    controller.show_login()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
