"""检测主窗口：本期/上期选择、开关、检测与结果弹窗。"""
from __future__ import annotations

import datetime as dt

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ..config import APP_TITLE
from ..repository import Repository
from .base_window import FramelessWindow
from .widgets import (
    FileCard,
    HistoryCard,
    MessageOverlay,
    ResultOverlay,
    ToggleSwitch,
)
from .worker import CheckWorker

GRADES = [
    "一年级", "二年级", "三年级", "四年级", "五年级", "六年级",
    "七年级", "八年级", "九年级", "高一", "高二", "高三",
]


def default_term_label(today: dt.date | None = None) -> str:
    d = today or dt.date.today()
    y, m = d.year, d.month
    if m >= 8:
        return f"{y}-{y + 1} 上学期"
    if m == 1:
        return f"{y - 1}-{y} 上学期"
    return f"{y - 1}-{y} 下学期"


class MainWindow(FramelessWindow):
    back_to_schools = pyqtSignal()

    def __init__(self, repo: Repository, school_id: int, school_name: str):
        super().__init__(
            APP_TITLE, f"{school_name} · 数据已加密", width=1020, height=700
        )
        self.repo = repo
        self.school_id = school_id
        self.school_name = school_name
        self._worker: CheckWorker | None = None
        self._overlay: QWidget | None = None
        self._terms: list[dict] = []
        self._build()
        self.reload_terms()

    # ------------------------------------------------------------ 界面
    def _build(self) -> None:
        lay = self.body_layout
        lay.setSpacing(12)

        head = QHBoxLayout()
        name = QLabel(self.school_name)
        name.setObjectName("Hero")
        head.addWidget(name)
        head.addStretch(1)
        back = QPushButton("← 返回学校列表")
        back.setObjectName("Link")
        back.setCursor(Qt.CursorShape.PointingHandCursor)
        back.clicked.connect(self.back_to_schools.emit)
        head.addWidget(back)
        lay.addLayout(head)

        sub = QLabel("选择本期表格 → 按需选择上期 → 一键检测并生成整改报告")
        sub.setObjectName("HeroSub")
        lay.addWidget(sub)

        cards = QHBoxLayout()
        cards.setSpacing(16)
        self.cur_card = FileCard("本期数据", required=True, hint="选择本学期视力检查表")
        self.hist_card = HistoryCard()
        cards.addWidget(self.cur_card, 1)
        cards.addWidget(self.hist_card, 1)
        lay.addLayout(cards)

        self.grade_combo = QComboBox()
        self.grade_combo.addItems(GRADES)
        self.grade_combo.setCurrentIndex(6)
        self.grade_combo.setFixedWidth(88)

        self.term_combo = QComboBox()
        self.term_combo.setEditable(True)
        self.term_combo.setFixedWidth(178)
        self.term_combo.currentTextChanged.connect(lambda _: self._update_term_hint())

        grade_tip = QLabel("年级")
        grade_tip.setObjectName("FileHint")
        term_tip = QLabel("学期")
        term_tip.setObjectName("FileHint")
        self.cur_card.add_extra(grade_tip)
        self.cur_card.add_extra(self.grade_combo)
        self.cur_card.add_extra(term_tip)
        self.cur_card.add_extra(self.term_combo)

        cfg = QHBoxLayout()
        cfg.setSpacing(10)
        self.toggle = ToggleSwitch(checked=True)
        cfg.addWidget(self.toggle)

        cfg_text = QVBoxLayout()
        cfg_text.setSpacing(1)
        cfg_title = QLabel("开启学籍号优先匹配")
        cfg_title.setStyleSheet("font-size: 13px; color: #23554D; font-weight: 500;")
        cfg_hint = QLabel("默认使用姓名 + 生日 + 性别匹配；开启后学籍号一致优先锁定")
        cfg_hint.setObjectName("ToggleHint")
        cfg_text.addWidget(cfg_title)
        cfg_text.addWidget(cfg_hint)
        cfg.addLayout(cfg_text)
        cfg.addStretch(1)

        self.term_hint = QLabel("")
        self.term_hint.setObjectName("FileHint")
        cfg.addWidget(self.term_hint)
        lay.addLayout(cfg)

        lay.addStretch(1)

        self.btn_start = QPushButton("开始检测")
        self.btn_start.setObjectName("Primary")
        self.btn_start.setFixedHeight(50)
        self.btn_start.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_start.clicked.connect(self._start)
        lay.addWidget(self.btn_start)

        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        self.progress.setFixedHeight(10)
        self.progress.setTextVisible(False)
        lay.addWidget(self.progress)

        self.status = QLabel("请选择本期数据文件后开始检测")
        self.status.setObjectName("Status")
        self.status.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(self.status)

        self.cur_card.file_selected.connect(lambda _: self._on_file_changed())
        self.cur_card.cleared.connect(self._on_file_changed)
        self.hist_card.changed.connect(self._on_file_changed)

    # ------------------------------------------------------------ 学期
    def reload_terms(self) -> None:
        self._terms = self.repo.list_terms(self.school_id)
        current = self.term_combo.currentText().strip() or default_term_label()

        blocked = self.term_combo.blockSignals(True)
        self.term_combo.clear()
        for term in self._terms:
            self.term_combo.addItem(term["label"])
        self.term_combo.setCurrentText(current)
        self.term_combo.blockSignals(blocked)

        self.hist_card.set_terms(self._terms)
        self._update_term_hint()

    def _update_term_hint(self) -> None:
        label = self.term_combo.currentText().strip()
        exists = any(t["label"] == label for t in self._terms)
        self.term_hint.setText("该学期已有数据，检测将覆盖旧记录" if exists else "")

    # ------------------------------------------------------------ 事件
    def _on_file_changed(self) -> None:
        parts = []
        if self.cur_card.path:
            parts.append("本期已就绪")
        term_id, hist_path = self.hist_card.current()
        if term_id or hist_path:
            parts.append("上期已就绪")
        self.status.setText(" · ".join(parts) if parts else "请选择本期数据文件后开始检测")

    def _set_busy(self, busy: bool) -> None:
        self.btn_start.setEnabled(not busy)
        self.btn_start.setText("正在检测…" if busy else "开始检测")
        self.cur_card.pick_btn.setEnabled(not busy)
        self.cur_card.clear_btn.setEnabled(not busy)
        self.toggle.setEnabled(not busy)
        self.term_combo.setEnabled(not busy)
        self.grade_combo.setEnabled(not busy)
        self.hist_card.combo.setEnabled(not busy)

    def _start(self) -> None:
        if self._worker is not None and self._worker.isRunning():
            return
        if not self.cur_card.path:
            self._show_overlay(
                MessageOverlay(
                    self,
                    "还没有选择文件",
                    "请先点击左侧「本期数据」卡片里的「选择文件」按钮，"
                    "选中本学期的视力检查表，再开始检测。",
                )
            )
            return

        term_label = self.term_combo.currentText().strip()
        if not term_label:
            self._show_overlay(
                MessageOverlay(
                    self, "请填写学期", "请选择或输入当前学期，例如「2026-2027 上学期」。"
                )
            )
            return

        history_term_id, history_path = self.hist_card.current()
        kind = (self.hist_card.combo.currentData() or {}).get("kind")
        if kind == "file" and not history_path:
            self._show_overlay(
                MessageOverlay(
                    self, "上期文件未选择",
                    "请在「上期历史数据」里选择一个文件，或改为不使用上期数据。",
                )
            )
            return

        self._set_busy(True)
        self.progress.setValue(2)
        self.status.setText("正在准备…")

        self._worker = CheckWorker(
            self.cur_card.path,
            history_path,
            self.toggle.isChecked(),
            None,
            self,
            repo=self.repo,
            school_id=self.school_id,
            term_label=term_label,
            history_term_id=history_term_id,
        )
        self._worker.progressed.connect(self._on_progress)
        self._worker.succeeded.connect(self._on_success)
        self._worker.failed.connect(self._on_failed)
        self._worker.start()

    def _on_progress(self, percent: int, text: str) -> None:
        self.progress.setValue(max(0, min(100, percent)))
        self.status.setText(text)

    def _on_success(self, outcome) -> None:
        self._set_busy(False)
        self.progress.setValue(100)
        self.reload_terms()
        self.status.setText(f"检测完成 · 报告：{outcome.report_path.name}")
        self._show_overlay(ResultOverlay(self, outcome, self))

    def _on_failed(self, message: str) -> None:
        self._set_busy(False)
        self.progress.setValue(0)
        self.status.setText("检测未完成，请检查文件后重试")
        self._show_overlay(MessageOverlay(self, "无法继续检测", message))

    # ------------------------------------------------------------ 遮罩
    def _show_overlay(self, overlay: QWidget) -> None:
        if self._overlay is not None:
            try:
                self._overlay.deleteLater()
            except RuntimeError:
                pass
        self._overlay = overlay
        overlay.setGeometry(self.rect())
        overlay.show()
        overlay.raise_()
        overlay.setFocus()

    def resizeEvent(self, event):  # noqa: N802
        super().resizeEvent(event)
        if self._overlay is not None:
            self._overlay.setGeometry(self.rect())

    def closeEvent(self, event):  # noqa: N802
        if self._worker is not None and self._worker.isRunning():
            self._worker.requestInterruption()
            self._worker.wait(3000)
        super().closeEvent(event)
