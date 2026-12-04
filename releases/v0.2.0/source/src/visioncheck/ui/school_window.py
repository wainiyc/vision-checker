"""学校列表：新建、进入、清空数据、删除。"""
from __future__ import annotations

from PyQt6.QtCore import Qt, QTimer, pyqtSignal
from PyQt6.QtWidgets import (
    QComboBox,
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from ..db import DbError
from ..repository import Repository
from .base_window import FramelessWindow
from .style import QSS
from .widgets import _shadow

STAGES = ["小学", "初中", "高中", "九年一贯", "完全中学", "其他"]


class BaseDialog(QDialog):
    """统一样式的模态对话框外壳。"""

    def __init__(self, parent, title: str, width: int = 460, height: int = 320):
        super().__init__(parent)
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.Dialog)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setStyleSheet(QSS)
        self.setModal(True)
        self.setFixedSize(width, height)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(16, 16, 16, 16)
        card = QFrame()
        card.setObjectName("Root")
        _shadow(card, blur=40, dy=12, alpha=70)
        outer.addWidget(card)

        self.layout_box = QVBoxLayout(card)
        self.layout_box.setContentsMargins(28, 24, 28, 22)
        self.layout_box.setSpacing(12)

        head = QLabel(title)
        head.setObjectName("DialogTitle")
        self.layout_box.addWidget(head)

    def add_error(self) -> QLabel:
        label = QLabel("")
        label.setObjectName("ErrorText")
        label.setWordWrap(True)
        self.layout_box.addWidget(label)
        return label


class SchoolDialog(BaseDialog):
    """新建学校。"""

    def __init__(self, parent=None):
        super().__init__(parent, "新建学校", width=460, height=356)
        box = self.layout_box

        box.addWidget(self._label("学校名称"))
        self.name = QLineEdit()
        self.name.setPlaceholderText("请输入学校全称")
        self.name.setFixedHeight(42)
        box.addWidget(self.name)

        box.addWidget(self._label("学制"))
        self.stage = QComboBox()
        self.stage.addItems(STAGES)
        self.stage.setFixedHeight(40)
        box.addWidget(self.stage)

        box.addWidget(self._label("备注（可选）"))
        self.note = QLineEdit()
        self.note.setPlaceholderText("如：2026 年秋季启用")
        self.note.setFixedHeight(40)
        box.addWidget(self.note)

        self.error = self.add_error()
        box.addStretch(1)

        row = QHBoxLayout()
        row.addStretch(1)
        cancel = QPushButton("取消")
        cancel.setObjectName("Ghost")
        cancel.setFixedHeight(40)
        cancel.setCursor(Qt.CursorShape.PointingHandCursor)
        cancel.clicked.connect(self.reject)
        row.addWidget(cancel)

        self.ok = QPushButton("创建")
        self.ok.setObjectName("Primary")
        self.ok.setFixedHeight(42)
        self.ok.setMinimumWidth(110)
        self.ok.setCursor(Qt.CursorShape.PointingHandCursor)
        self.ok.clicked.connect(self._accept)
        row.addWidget(self.ok)
        box.addLayout(row)

    def _label(self, text: str) -> QLabel:
        label = QLabel(text)
        label.setObjectName("FieldLabel")
        return label

    def _accept(self) -> None:
        if not self.name.text().strip():
            self.error.setText("请输入学校名称")
            return
        super().accept()

    def values(self) -> tuple[str, str, str]:
        return self.name.text().strip(), self.stage.currentText(), self.note.text().strip()


class ConfirmByNameDialog(BaseDialog):
    """输入名称一致才能确认的危险操作。"""

    def __init__(self, parent, title: str, message: str, expect: str):
        super().__init__(parent, title, width=480, height=330)
        self._expect = expect
        box = self.layout_box

        tip = QLabel(message)
        tip.setObjectName("NoteText")
        tip.setWordWrap(True)
        box.addWidget(tip)

        hint = QLabel(f"请输入「{expect}」以确认：")
        hint.setObjectName("FieldLabel")
        box.addWidget(hint)

        self.input = QLineEdit()
        self.input.setPlaceholderText(expect)
        self.input.setFixedHeight(42)
        self.input.textChanged.connect(self._check)
        box.addWidget(self.input)

        self.error = self.add_error()
        box.addStretch(1)

        row = QHBoxLayout()
        row.addStretch(1)
        cancel = QPushButton("取消")
        cancel.setObjectName("Ghost")
        cancel.setFixedHeight(40)
        cancel.clicked.connect(self.reject)
        row.addWidget(cancel)

        self.ok = QPushButton("确认")
        self.ok.setObjectName("Danger")
        self.ok.setFixedHeight(40)
        self.ok.setMinimumWidth(100)
        self.ok.setEnabled(False)
        self.ok.clicked.connect(self.accept)
        row.addWidget(self.ok)
        box.addLayout(row)

    def _check(self) -> None:
        self.ok.setEnabled(self.input.text().strip() == self._expect)


class SchoolWindow(FramelessWindow):
    school_selected = pyqtSignal(int, str)
    change_password = pyqtSignal()
    locked = pyqtSignal()

    def __init__(self, repo: Repository):
        super().__init__("选择学校", "数据存储在本机加密数据库", width=960, height=672)
        self.repo = repo
        self._toast_timer = QTimer(self)
        self._toast_timer.setSingleShot(True)
        self._toast_timer.timeout.connect(lambda: self.hint.hide())
        self._build()
        self.refresh()

    # ------------------------------------------------------------ 界面
    def _build(self) -> None:
        lay = self.body_layout

        head = QHBoxLayout()
        title = QLabel("我的学校")
        title.setObjectName("Hero")
        head.addWidget(title)
        head.addStretch(1)

        pwd_link = QPushButton("变更密码")
        pwd_link.setObjectName("Link")
        pwd_link.setCursor(Qt.CursorShape.PointingHandCursor)
        pwd_link.clicked.connect(self.change_password.emit)
        head.addWidget(pwd_link)

        lock_link = QPushButton("锁定")
        lock_link.setObjectName("Link")
        lock_link.setCursor(Qt.CursorShape.PointingHandCursor)
        lock_link.clicked.connect(self.locked.emit)
        head.addWidget(lock_link)
        lay.addLayout(head)

        sub = QLabel("同一台电脑可管理多所学校，数据互不影响")
        sub.setObjectName("HeroSub")
        lay.addWidget(sub)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.host = QWidget()
        self.host.setStyleSheet("background: transparent;")
        self.list_layout = QVBoxLayout(self.host)
        self.list_layout.setContentsMargins(0, 4, 6, 4)
        self.list_layout.setSpacing(12)
        self.list_layout.addStretch(1)
        self.scroll.setWidget(self.host)
        lay.addWidget(self.scroll, 1)

        self.hint = QLabel("")
        self.hint.setObjectName("ErrorText")
        self.hint.hide()
        lay.addWidget(self.hint)

        bottom = QHBoxLayout()
        self.new_btn = QPushButton("＋ 新建学校")
        self.new_btn.setObjectName("Primary")
        self.new_btn.setFixedHeight(46)
        self.new_btn.setMinimumWidth(180)
        self.new_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.new_btn.clicked.connect(self._new_school)
        bottom.addWidget(self.new_btn)
        bottom.addStretch(1)
        lay.addLayout(bottom)

    # ------------------------------------------------------------ 列表
    def refresh(self) -> None:
        while self.list_layout.count() > 1:
            item = self.list_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()

        schools = self.repo.list_schools()
        if not schools:
            empty = QLabel("还没有学校\n点击下方「新建学校」开始")
            empty.setObjectName("HeroSub")
            empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
            empty.setMinimumHeight(200)
            self.list_layout.insertWidget(0, empty)
            return

        for index, school in enumerate(schools):
            self.list_layout.insertWidget(index, self._card(school))

    def _card(self, school: dict) -> QFrame:
        card = QFrame()
        card.setObjectName("SchoolCard")
        card.setMinimumHeight(94)

        row = QHBoxLayout(card)
        row.setContentsMargins(20, 14, 18, 14)
        row.setSpacing(12)

        info = QVBoxLayout()
        info.setSpacing(4)
        name = QLabel(school["name"])
        name.setObjectName("SchoolName")
        info.addWidget(name)

        parts = []
        if school.get("stage"):
            parts.append(school["stage"])
        parts.append(f"{school['term_count']} 个学期")
        parts.append(f"{school['student_count']} 名学生")
        meta = QLabel(" · ".join(parts))
        meta.setObjectName("SchoolMeta")
        info.addWidget(meta)
        row.addLayout(info, 1)

        enter = QPushButton("进入")
        enter.setObjectName("Ghost")
        enter.setFixedHeight(36)
        enter.setMinimumWidth(78)
        enter.setCursor(Qt.CursorShape.PointingHandCursor)
        enter.clicked.connect(
            lambda _, sid=school["id"], sname=school["name"]: self.school_selected.emit(sid, sname)
        )
        row.addWidget(enter)

        has_data = school["term_count"] > 0 or school["student_count"] > 0

        clear_btn = QPushButton("清空数据")
        clear_btn.setObjectName("Danger")
        clear_btn.setFixedHeight(36)
        clear_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        clear_btn.setEnabled(has_data)
        clear_btn.clicked.connect(lambda _, s=school: self._clear_school(s))
        row.addWidget(clear_btn)

        delete_btn = QPushButton("删除")
        delete_btn.setObjectName("Danger")
        delete_btn.setFixedHeight(36)
        delete_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        delete_btn.setEnabled(not has_data)
        if has_data:
            delete_btn.setToolTip("该校仍有数据，请先清空数据")
        delete_btn.clicked.connect(lambda _, s=school: self._delete_school(s))
        row.addWidget(delete_btn)

        return card

    # ------------------------------------------------------------ 操作
    def _new_school(self) -> None:
        dialog = SchoolDialog(self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        name, stage, note = dialog.values()
        try:
            self.repo.add_school(name, stage, note)
        except DbError as exc:
            self._show_error(str(exc))
            return
        self.refresh()

    def _clear_school(self, school: dict) -> None:
        dialog = ConfirmByNameDialog(
            self,
            "清空学校数据",
            f"将删除「{school['name']}」的全部学期、学生与检测记录，学校本身保留。\n"
            "该操作不可撤销。",
            school["name"],
        )
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        try:
            self.repo.clear_school_data(school["id"])
        except DbError as exc:
            self._show_error(str(exc))
            return
        self.refresh()

    def _delete_school(self, school: dict) -> None:
        dialog = ConfirmByNameDialog(
            self,
            "删除学校",
            f"将删除学校「{school['name']}」。\n该校当前没有数据，可以安全删除。",
            school["name"],
        )
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        try:
            self.repo.delete_school(school["id"])
        except DbError as exc:
            self._show_error(str(exc))
            return
        self.refresh()

    def _show_error(self, message: str) -> None:
        self.hint.setText(message)
        self.hint.show()
        self._toast_timer.start(4000)
