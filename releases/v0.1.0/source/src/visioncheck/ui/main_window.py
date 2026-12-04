"""主窗口：无边框、双卡片、渐变主按钮。"""
from __future__ import annotations

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QIcon
from PyQt6.QtWidgets import (
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ..config import APP_TITLE
from .style import QSS
from .widgets import (
    FileCard,
    MessageOverlay,
    ResultOverlay,
    TitleBar,
    ToggleSwitch,
    _shadow,
    make_app_icon,
)
from .worker import CheckWorker

GRADES = [
    "一年级", "二年级", "三年级", "四年级", "五年级", "六年级",
    "七年级", "八年级", "九年级", "高一", "高二", "高三",
]


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(APP_TITLE)
        self.setWindowIcon(make_app_icon())
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.Window)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setMinimumSize(940, 660)
        self.resize(1020, 664)
        self.setStyleSheet(QSS)

        self._worker: CheckWorker | None = None
        self._overlay: QWidget | None = None
        self._build()
        self._center()

    # ------------------------------------------------------------ 构建界面
    def _build(self) -> None:
        central = QWidget()
        central.setObjectName("Outer")
        self.setCentralWidget(central)

        outer = QVBoxLayout(central)
        outer.setContentsMargins(18, 18, 18, 18)
        outer.setSpacing(0)
        self._outer = outer

        root = QFrame()
        root.setObjectName("Root")
        _shadow(root, blur=36, dy=10, alpha=45)
        outer.addWidget(root)
        self._root = root

        inner = QVBoxLayout(root)
        inner.setContentsMargins(0, 0, 0, 0)
        inner.setSpacing(0)

        titlebar = TitleBar(APP_TITLE, "上报前的最后一道防线")
        titlebar.minimize_requested.connect(self.showMinimized)
        titlebar.maximize_requested.connect(self._toggle_max)
        titlebar.close_requested.connect(self.close)
        inner.addWidget(titlebar)

        content = QWidget()
        inner.addWidget(content, 1)
        cl = QVBoxLayout(content)
        cl.setContentsMargins(34, 4, 34, 22)
        cl.setSpacing(14)

        hero = QLabel("三步完成视力数据自查")
        hero.setObjectName("Hero")
        cl.addWidget(hero)

        sub = QLabel("选择本期表格 → 按需选择上期表格 → 一键检测并生成整改报告")
        sub.setObjectName("HeroSub")
        cl.addWidget(sub)

        cards = QHBoxLayout()
        cards.setSpacing(16)
        self.cur_card = FileCard("本期数据", required=True, hint="选择本学期视力检查表")
        self.hist_card = FileCard(
            "上期历史数据", required=False,
            hint="留空则只执行当期 P0 / P1 / P3 检测，不做纵向对比",
        )
        cards.addWidget(self.cur_card, 1)
        cards.addWidget(self.hist_card, 1)
        cl.addLayout(cards)

        self.grade_combo = QComboBox()
        self.grade_combo.addItems(GRADES)
        self.grade_combo.setCurrentIndex(6)
        self.grade_combo.setFixedWidth(96)

        self.term_combo = QComboBox()
        self.term_combo.addItems(["上学期", "下学期"])
        self.term_combo.setFixedWidth(92)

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
        cfg.setContentsMargins(2, 2, 2, 2)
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
        cl.addLayout(cfg)

        cl.addStretch(1)

        self.btn_start = QPushButton("开始检测")
        self.btn_start.setObjectName("Primary")
        self.btn_start.setFixedHeight(50)
        self.btn_start.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_start.clicked.connect(self._start)
        cl.addWidget(self.btn_start)

        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        self.progress.setFixedHeight(10)
        self.progress.setTextVisible(False)
        cl.addWidget(self.progress)

        self.status = QLabel("请选择本期数据文件后开始检测")
        self.status.setObjectName("Status")
        self.status.setAlignment(Qt.AlignmentFlag.AlignCenter)
        cl.addWidget(self.status)

        self.cur_card.file_selected.connect(lambda _: self._on_file_changed())
        self.cur_card.cleared.connect(self._on_file_changed)
        self.hist_card.file_selected.connect(lambda _: self._on_file_changed())
        self.hist_card.cleared.connect(self._on_file_changed)

    def _center(self) -> None:
        screen = self.screen()
        if screen is None:
            return
        geo = self.frameGeometry()
        geo.moveCenter(screen.availableGeometry().center())
        self.move(geo.topLeft())

    # ------------------------------------------------------------ 窗口行为
    def _toggle_max(self) -> None:
        if self.isMaximized():
            self.showNormal()
            self._outer.setContentsMargins(18, 18, 18, 18)
            self._root.setProperty("flat", False)
            _shadow(self._root, blur=36, dy=10, alpha=45)
        else:
            self.showMaximized()
            self._outer.setContentsMargins(0, 0, 0, 0)
            self._root.setProperty("flat", True)
            self._root.setGraphicsEffect(None)
        self._root.style().unpolish(self._root)
        self._root.style().polish(self._root)
        self._root.update()

    def resizeEvent(self, event):  # noqa: N802
        super().resizeEvent(event)
        if self._overlay is not None:
            self._overlay.setGeometry(self.rect())

    def closeEvent(self, event):  # noqa: N802
        if self._worker is not None and self._worker.isRunning():
            self._worker.requestInterruption()
            self._worker.wait(3000)
        super().closeEvent(event)

    # ------------------------------------------------------------ 事件
    def _on_file_changed(self) -> None:
        parts = []
        if self.cur_card.path:
            parts.append("本期已就绪")
        if self.hist_card.path:
            parts.append("上期已就绪")
        self.status.setText(" · ".join(parts) if parts else "请选择本期数据文件后开始检测")

    def _set_busy(self, busy: bool) -> None:
        self.btn_start.setEnabled(not busy)
        self.btn_start.setText("正在检测…" if busy else "开始检测")
        for card in (self.cur_card, self.hist_card):
            card.pick_btn.setEnabled(not busy)
            card.clear_btn.setEnabled(not busy)
        self.toggle.setEnabled(not busy)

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

        self._set_busy(True)
        self.progress.setValue(2)
        self.status.setText("正在准备…")

        self._worker = CheckWorker(
            self.cur_card.path,
            self.hist_card.path,
            self.toggle.isChecked(),
            None,
            self,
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
        self.status.setText(f"检测完成 · 报告：{outcome.report_path.name}")
        self._show_overlay(ResultOverlay(self, outcome, self))

    def _on_failed(self, message: str) -> None:
        self._set_busy(False)
        self.progress.setValue(0)
        self.status.setText("检测未完成，请检查文件后重试")
        self._show_overlay(
            MessageOverlay(self, "无法继续检测", message)
        )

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

    def _clear_overlay(self) -> None:
        self._overlay = None
