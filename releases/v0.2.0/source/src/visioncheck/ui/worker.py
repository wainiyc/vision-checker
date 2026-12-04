"""后台检测线程：把流水线放进子线程，避免界面卡死。"""
from __future__ import annotations

from PyQt6.QtCore import QThread, pyqtSignal

from ..io_loader import LoadError
from ..pipeline import run_check


class CheckWorker(QThread):
    progressed = pyqtSignal(int, str)
    succeeded = pyqtSignal(object)
    failed = pyqtSignal(str)

    def __init__(self, current_path: str, history_path: str | None,
                 use_id: bool, out_dir: str | None = None, parent=None,
                 repo=None, school_id: int | None = None,
                 term_label: str | None = None, history_term_id: int | None = None):
        super().__init__(parent)
        self._current_path = current_path
        self._history_path = history_path
        self._use_id = use_id
        self._out_dir = out_dir
        self._repo = repo
        self._school_id = school_id
        self._term_label = term_label
        self._history_term_id = history_term_id

    def run(self) -> None:  # noqa: D401
        try:
            outcome = run_check(
                self._current_path,
                self._history_path,
                use_id=self._use_id,
                out_dir=self._out_dir,
                progress=self._on_progress,
                repo=self._repo,
                school_id=self._school_id,
                term_label=self._term_label,
                history_term_id=self._history_term_id,
            )
        except LoadError as exc:
            self.failed.emit(str(exc))
            return
        except MemoryError:
            self.failed.emit("数据量过大导致内存不足，请拆分表格后重试。")
            return
        except Exception as exc:  # noqa: BLE001
            self.failed.emit(f"检测过程出错：{exc}")
            return
        self.succeeded.emit(outcome)

    def _on_progress(self, percent: int, text: str) -> None:
        self.progressed.emit(int(percent), str(text))
