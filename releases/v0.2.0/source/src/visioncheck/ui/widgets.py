"""自绘控件：标题栏、开关、文件卡片、结果弹窗。"""
from __future__ import annotations

import os
from pathlib import Path

from PyQt6.QtCore import (
    QEasingCurve,
    QPropertyAnimation,
    QRectF,
    Qt,
    pyqtProperty,
    pyqtSignal,
)
from PyQt6.QtGui import (
    QBrush,
    QColor,
    QIcon,
    QLinearGradient,
    QPainter,
    QPixmap,
)
from PyQt6.QtWidgets import (
    QComboBox,
    QDialog,
    QFileDialog,
    QFrame,
    QGraphicsDropShadowEffect,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from ..io_loader import quick_row_count


# ------------------------------------------------------------------ 图形资源
def make_logo_pixmap(size: int = 28) -> QPixmap:
    pm = QPixmap(size, size)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    grad = QLinearGradient(0, 0, size, size)
    grad.setColorAt(0.0, QColor("#35B195"))
    grad.setColorAt(1.0, QColor("#5ACFB0"))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QBrush(grad))
    p.drawRoundedRect(QRectF(0, 0, size, size), size * 0.3, size * 0.3)
    p.setBrush(QColor("#FFFFFF"))
    p.drawEllipse(QRectF(size * 0.20, size * 0.35, size * 0.60, size * 0.30))
    p.setBrush(QColor("#2FA98B"))
    p.drawEllipse(QRectF(size * 0.42, size * 0.43, size * 0.16, size * 0.14))
    p.end()
    return pm


def make_app_icon() -> QIcon:
    icon = QIcon()
    for size in (16, 32, 48, 64, 128, 256):
        icon.addPixmap(make_logo_pixmap(size))
    return icon


def _shadow(widget: QWidget, blur: int = 34, dy: int = 8, alpha: int = 38) -> None:
    effect = QGraphicsDropShadowEffect(widget)
    effect.setBlurRadius(blur)
    effect.setOffset(0, dy)
    effect.setColor(QColor(16, 60, 54, alpha))
    widget.setGraphicsEffect(effect)


# ------------------------------------------------------------------ 标题栏
class TitleBar(QWidget):
    minimize_requested = pyqtSignal()
    maximize_requested = pyqtSignal()
    close_requested = pyqtSignal()

    def __init__(self, title: str, subtitle: str = "", parent=None,
                 show_minimize: bool = True, show_maximize: bool = True):
        super().__init__(parent)
        self.setObjectName("TitleBar")
        self.setFixedHeight(58)
        self._press = None
        self._maximizable = show_maximize

        lay = QHBoxLayout(self)
        lay.setContentsMargins(22, 0, 14, 0)
        lay.setSpacing(10)

        logo = QLabel()
        logo.setPixmap(make_logo_pixmap(28))
        logo.setFixedSize(28, 28)
        lay.addWidget(logo)

        box = QVBoxLayout()
        box.setSpacing(1)
        box.setContentsMargins(0, 0, 0, 0)
        name = QLabel(title)
        name.setObjectName("AppTitle")
        self.subtitle = QLabel(subtitle)
        self.subtitle.setObjectName("AppSub")
        box.addWidget(name)
        box.addWidget(self.subtitle)
        lay.addLayout(box)
        lay.addStretch(1)

        buttons = []
        if show_minimize:
            buttons.append(("–", "WinBtn", self.minimize_requested))
        if show_maximize:
            buttons.append(("□", "WinBtn", self.maximize_requested))
        buttons.append(("✕", "WinClose", self.close_requested))

        for text, obj, signal in buttons:
            btn = QPushButton(text)
            btn.setObjectName(obj)
            btn.setFixedSize(34, 28)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(signal.emit)
            lay.addWidget(btn)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._press = (
                event.globalPosition().toPoint()
                - self.window().frameGeometry().topLeft()
            )

    def mouseMoveEvent(self, event):
        if self._press is None:
            return
        if not (event.buttons() & Qt.MouseButton.LeftButton):
            return
        window = self.window()
        if window.isMaximized():
            return
        window.move(event.globalPosition().toPoint() - self._press)

    def mouseReleaseEvent(self, event):
        self._press = None

    def mouseDoubleClickEvent(self, event):
        if self._maximizable:
            self.maximize_requested.emit()


# ------------------------------------------------------------------ 开关
class ToggleSwitch(QWidget):
    toggled = pyqtSignal(bool)

    def __init__(self, checked: bool = True, parent=None):
        super().__init__(parent)
        self.setFixedSize(46, 26)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self._checked = bool(checked)
        self._offset = 1.0 if checked else 0.0
        self._anim = QPropertyAnimation(self, b"offset", self)
        self._anim.setDuration(150)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)

    def _get_offset(self) -> float:
        return self._offset

    def _set_offset(self, value: float) -> None:
        self._offset = float(value)
        self.update()

    offset = pyqtProperty(float, _get_offset, _set_offset)

    def isChecked(self) -> bool:
        return self._checked

    def setChecked(self, value: bool) -> None:
        if self._checked == value:
            return
        self._checked = value
        self._animate()
        self.toggled.emit(value)

    def _animate(self) -> None:
        self._anim.stop()
        self._anim.setStartValue(self._offset)
        self._anim.setEndValue(1.0 if self._checked else 0.0)
        self._anim.start()

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._checked = not self._checked
            self._animate()
            self.toggled.emit(self._checked)

    def paintEvent(self, event):  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)

        grad = QLinearGradient(0, 0, 46, 0)
        if self._checked:
            grad.setColorAt(0.0, QColor("#2FA98B"))
            grad.setColorAt(1.0, QColor("#56CCAD"))
        else:
            grad.setColorAt(0.0, QColor("#CADBD7"))
            grad.setColorAt(1.0, QColor("#DCE9E5"))
        p.setBrush(QBrush(grad))
        p.drawRoundedRect(QRectF(0, 0, 46, 26), 13, 13)

        diameter = 20.0
        x = 3 + self._offset * (46 - diameter - 6)
        p.setBrush(QColor("#FFFFFF"))
        p.drawEllipse(QRectF(x, 3, diameter, diameter))
        p.end()


# ------------------------------------------------------------------ 文件卡片
class FileCard(QFrame):
    file_selected = pyqtSignal(str)
    cleared = pyqtSignal()

    def __init__(self, title: str, required: bool = True, hint: str = "", parent=None):
        super().__init__(parent)
        self.setObjectName("Card")
        self.setFixedHeight(222)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self._path: str | None = None

        lay = QVBoxLayout(self)
        lay.setContentsMargins(22, 18, 22, 18)
        lay.setSpacing(10)

        head = QHBoxLayout()
        head.setSpacing(8)
        title_label = QLabel(title)
        title_label.setObjectName("CardTitle")
        head.addWidget(title_label)
        badge = QLabel("必填" if required else "可选")
        badge.setObjectName("BadgeRequired" if required else "BadgeOptional")
        head.addWidget(badge)
        head.addStretch(1)
        lay.addLayout(head)

        self.name_label = QLabel("尚未选择文件")
        self.name_label.setObjectName("FileNameEmpty")
        self.name_label.setWordWrap(True)
        lay.addWidget(self.name_label)

        self.hint_label = QLabel(hint)
        self.hint_label.setObjectName("FileHint")
        self.hint_label.setWordWrap(True)
        lay.addWidget(self.hint_label)

        lay.addStretch(1)

        self.extra_layout = QHBoxLayout()
        self.extra_layout.setSpacing(8)
        self.extra_layout.setContentsMargins(0, 0, 0, 2)
        self.extra_layout.addStretch(1)
        lay.addLayout(self.extra_layout)

        row = QHBoxLayout()
        row.setSpacing(8)
        self.pick_btn = QPushButton("选择文件")
        self.pick_btn.setObjectName("Ghost")
        self.pick_btn.setMinimumWidth(112)
        self.pick_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.pick_btn.clicked.connect(self._pick)
        row.addWidget(self.pick_btn)

        self.clear_btn = QPushButton("清除")
        self.clear_btn.setObjectName("Ghost")
        self.clear_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.clear_btn.clicked.connect(self._clear)
        self.clear_btn.hide()
        row.addWidget(self.clear_btn)
        row.addStretch(1)
        lay.addLayout(row)

    @property
    def path(self) -> str | None:
        return self._path

    def add_extra(self, widget: QWidget) -> None:
        index = max(self.extra_layout.count() - 1, 0)
        self.extra_layout.insertWidget(index, widget)

    def _pick(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "选择 Excel 文件", "", "Excel 文件 (*.xlsx *.xlsm)"
        )
        if path:
            self.set_file(path)

    def set_file(self, path: str) -> None:
        self._path = path
        p = Path(path)
        self.name_label.setText(p.name)
        self.name_label.setObjectName("FileName")
        self.name_label.style().unpolish(self.name_label)
        self.name_label.style().polish(self.name_label)
        rows = quick_row_count(p)
        self.hint_label.setText(f"共 {rows} 行数据" if rows else "文件已载入，行数待检测")
        self.clear_btn.show()
        self.pick_btn.setText("重新选择")
        self.file_selected.emit(path)

    def _clear(self) -> None:
        self._path = None
        self.name_label.setText("尚未选择文件")
        self.name_label.setObjectName("FileNameEmpty")
        self.name_label.style().unpolish(self.name_label)
        self.name_label.style().polish(self.name_label)
        self.hint_label.setText("")
        self.clear_btn.hide()
        self.pick_btn.setText("选择文件")
        self.cleared.emit()

    def set_error_hint(self, text: str) -> None:
        self.hint_label.setText(text)


# ------------------------------------------------------------------ 上期数据卡片
class HistoryCard(QFrame):
    """上期数据来源：不使用 / 数据库中的学期 / 从文件选择。"""

    changed = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("Card")
        self.setFixedHeight(222)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self._file_path: str | None = None

        lay = QVBoxLayout(self)
        lay.setContentsMargins(22, 18, 22, 18)
        lay.setSpacing(10)

        head = QHBoxLayout()
        head.setSpacing(8)
        title = QLabel("上期历史数据")
        title.setObjectName("CardTitle")
        head.addWidget(title)
        badge = QLabel("可选")
        badge.setObjectName("BadgeOptional")
        head.addWidget(badge)
        head.addStretch(1)
        lay.addLayout(head)

        self.combo = QComboBox()
        self.combo.setFixedHeight(38)
        self.combo.currentIndexChanged.connect(self._on_change)
        lay.addWidget(self.combo)

        self.info = QLabel("")
        self.info.setObjectName("FileHint")
        self.info.setWordWrap(True)
        lay.addWidget(self.info)

        lay.addStretch(1)

        tip = QLabel("选择数据库中的学期可免去每次找文件")
        tip.setObjectName("FileHint")
        lay.addWidget(tip)

        self.set_terms([])

    # ------------------------------------------------------------ 数据
    def set_terms(self, terms: list[dict]) -> None:
        blocked = self.combo.blockSignals(True)
        self.combo.clear()
        self.combo.addItem("不使用上期数据", {"kind": "none"})
        for term in terms:
            self.combo.addItem(
                f"数据库：{term['label']}（{term['row_count']} 行）",
                {"kind": "db", "id": term["id"]},
            )
        self.combo.addItem("从文件选择…", {"kind": "file"})
        self.combo.blockSignals(blocked)
        self.combo.setCurrentIndex(0)
        self._on_change()

    def current(self) -> tuple[int | None, str | None]:
        data = self.combo.currentData() or {"kind": "none"}
        if data["kind"] == "db":
            return int(data["id"]), None
        if data["kind"] == "file" and self._file_path:
            return None, self._file_path
        return None, None

    # ------------------------------------------------------------ 交互
    def _on_change(self) -> None:
        data = self.combo.currentData() or {"kind": "none"}
        kind = data["kind"]

        if kind == "none":
            self._file_path = None
            self.info.setText("留空则只执行当期 P0 / P1 / P3 检测，不做纵向对比")
        elif kind == "db":
            self.info.setText("上期数据来自加密数据库，无需再选文件")
        elif kind == "file":
            if not self._pick_file():
                blocked = self.combo.blockSignals(True)
                self.combo.setCurrentIndex(0)
                self.combo.blockSignals(blocked)
                self._file_path = None
                self.info.setText("留空则只执行当期 P0 / P1 / P3 检测，不做纵向对比")
                self.changed.emit()
                return
            self.info.setText(f"文件：{Path(self._file_path).name}")
        self.changed.emit()

    def _pick_file(self) -> bool:
        path, _ = QFileDialog.getOpenFileName(
            self, "选择上期 Excel 文件", "", "Excel 文件 (*.xlsx *.xlsm *.xls)"
        )
        if not path:
            return False
        self._file_path = path
        return True


# ------------------------------------------------------------------ 统计标签
_ChipStyle = {
    "P0": ("#FDECEC", "#B03A2E"),
    "P1": ("#FFF6E0", "#9C6F13"),
    "P2": ("#FFF0E4", "#AE5E17"),
    "P3": ("#F1ECFB", "#6A4CA8"),
    "OK": ("#E8F6EE", "#1E8449"),
}


class StatChip(QLabel):
    def __init__(self, level: str, text: str, active: bool = True, parent=None):
        super().__init__(text, parent)
        bg, fg = _ChipStyle.get(level if active else "OK", _ChipStyle["OK"])
        self.setStyleSheet(
            f"background: {bg}; color: {fg}; border-radius: 11px;"
            f" padding: 9px 14px; font-weight: 600; font-size: 12.5px;"
        )
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)


# ------------------------------------------------------------------ 结果弹窗
class ResultOverlay(QWidget):
    open_folder = pyqtSignal(str)
    dismiss = pyqtSignal()

    def __init__(self, parent: QWidget, outcome, parent_window=None):
        super().__init__(parent)
        self.setObjectName("Overlay")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setStyleSheet("#Overlay { background: rgba(10, 38, 34, 0.55); }")
        self._outcome = outcome
        self._parent_window = parent_window or parent
        self._build(outcome)
        self.setGeometry(parent.rect())
        self.raise_()

    def _build(self, outcome) -> None:
        outer = QVBoxLayout(self)
        outer.setContentsMargins(40, 40, 40, 40)
        outer.addStretch(1)

        card = QFrame()
        card.setObjectName("DialogCard")
        card.setFixedWidth(540)
        _shadow(card, blur=40, dy=12, alpha=70)
        outer.addWidget(card, alignment=Qt.AlignmentFlag.AlignHCenter)
        outer.addStretch(1)

        lay = QVBoxLayout(card)
        lay.setContentsMargins(32, 26, 32, 26)
        lay.setSpacing(14)

        head = QHBoxLayout()
        head.setSpacing(12)
        mark = QLabel("✓")
        mark.setFixedSize(42, 42)
        mark.setAlignment(Qt.AlignmentFlag.AlignCenter)
        mark.setStyleSheet(
            "background: #E8F6EE; color: #1E8449; border-radius: 21px;"
            " font-size: 22px; font-weight: 700;"
        )
        head.addWidget(mark)

        title_box = QVBoxLayout()
        title_box.setSpacing(2)
        title = QLabel("检测完成")
        title.setObjectName("DialogTitle")
        sub = QLabel(
            f"本期 {outcome.table.n_rows} 条记录 · 用时 {outcome.elapsed:.1f} 秒"
        )
        sub.setObjectName("DialogSub")
        title_box.addWidget(title)
        title_box.addWidget(sub)
        head.addLayout(title_box)
        head.addStretch(1)
        lay.addLayout(head)

        counts = outcome.counts
        grid = QGridLayout()
        grid.setHorizontalSpacing(10)
        grid.setVerticalSpacing(10)
        items = [
            ("P0", f"P0 格式错误  {counts.get('P0', 0)} 处"),
            ("P1", f"P1 逻辑异常  {counts.get('P1', 0)} 处"),
            ("P2", f"P2 纵向异常  {counts.get('P2', 0)} 人"),
            ("P3", f"P3 批量雷同  {counts.get('P3', 0)} 处"),
        ]
        for i, (level, text) in enumerate(items):
            grid.addWidget(StatChip(level, text, counts.get(level, 0) > 0), i // 2, i % 2)
        lay.addLayout(grid)

        notes = getattr(outcome, "notes", None) or []
        if notes:
            shown = notes[:3]
            more = len(notes) - len(shown)
            text = "\n".join(f"· {n}" for n in shown)
            if more > 0:
                text += f"\n· 另有 {more} 条提示，详见报告备注"
            note = QLabel(text)
            note.setObjectName("NoteText")
            note.setWordWrap(True)
            note.setMaximumHeight(120)
            lay.addWidget(note)
        else:
            tip = QLabel(
                "已与上期数据完成逐人对比" if outcome.match else "未提供上期数据，仅执行当期检测"
            )
            tip.setObjectName("NoteText")
            lay.addWidget(tip)

        path_label = QLabel(f"报告已保存：{outcome.report_path.name}")
        path_label.setObjectName("DialogSub")
        path_label.setWordWrap(True)
        lay.addWidget(path_label)

        buttons = QHBoxLayout()
        buttons.setSpacing(10)
        buttons.addStretch(1)
        close_btn = QPushButton("关闭")
        close_btn.setObjectName("Ghost")
        close_btn.setFixedHeight(40)
        close_btn.setMinimumWidth(88)
        close_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        close_btn.clicked.connect(self._dismiss)
        buttons.addWidget(close_btn)

        open_btn = QPushButton("打开结果文件夹")
        open_btn.setObjectName("Primary")
        open_btn.setFixedHeight(44)
        open_btn.setMinimumWidth(168)
        open_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        open_btn.clicked.connect(self._open)
        buttons.addWidget(open_btn)
        lay.addLayout(buttons)

    def _open(self) -> None:
        folder = Path(self._outcome.report_path).parent
        try:
            os.startfile(str(folder))  # noqa: S606
        except Exception:
            pass
        self.open_folder.emit(str(folder))

    def _dismiss(self) -> None:
        self.dismiss.emit()
        self.hide()
        self.deleteLater()

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape:
            self._dismiss()
        else:
            super().keyPressEvent(event)


# ------------------------------------------------------------------ 提示弹窗
class MessageOverlay(QWidget):
    dismiss = pyqtSignal()

    def __init__(self, parent: QWidget, title: str, message: str, emoji: str = "!"):
        super().__init__(parent)
        self.setObjectName("Overlay")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setStyleSheet("#Overlay { background: rgba(10, 38, 34, 0.55); }")

        outer = QVBoxLayout(self)
        outer.setContentsMargins(40, 40, 40, 40)
        outer.addStretch(1)

        card = QFrame()
        card.setObjectName("DialogCard")
        card.setFixedWidth(480)
        _shadow(card, blur=40, dy=12, alpha=70)
        outer.addWidget(card, alignment=Qt.AlignmentFlag.AlignHCenter)
        outer.addStretch(1)

        lay = QVBoxLayout(card)
        lay.setContentsMargins(30, 26, 30, 24)
        lay.setSpacing(14)

        head = QHBoxLayout()
        head.setSpacing(12)
        mark = QLabel(emoji)
        mark.setFixedSize(40, 40)
        mark.setAlignment(Qt.AlignmentFlag.AlignCenter)
        mark.setStyleSheet(
            "background: #FDECEC; color: #C0392B; border-radius: 20px;"
            " font-size: 20px; font-weight: 700;"
        )
        head.addWidget(mark)
        title_label = QLabel(title)
        title_label.setObjectName("DialogTitle")
        head.addWidget(title_label)
        head.addStretch(1)
        lay.addLayout(head)

        body = QLabel(message)
        body.setWordWrap(True)
        body.setObjectName("NoteText")
        lay.addWidget(body)

        row = QHBoxLayout()
        row.addStretch(1)
        ok = QPushButton("知道了")
        ok.setObjectName("Primary")
        ok.setFixedHeight(42)
        ok.setMinimumWidth(120)
        ok.setCursor(Qt.CursorShape.PointingHandCursor)
        ok.clicked.connect(self._close)
        row.addWidget(ok)
        lay.addLayout(row)

        self.setGeometry(parent.rect())
        self.raise_()

    def _close(self) -> None:
        self.dismiss.emit()
        self.hide()
        self.deleteLater()

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape:
            self._close()
        else:
            super().keyPressEvent(event)
