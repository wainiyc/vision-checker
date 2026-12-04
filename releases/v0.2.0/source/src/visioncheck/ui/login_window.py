"""登录与首次设置：密码、恢复码展示、恢复码重置。"""
from __future__ import annotations

from PyQt6.QtCore import Qt, QTimer, pyqtSignal
from PyQt6.QtWidgets import (
    QApplication,
    QCheckBox,
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ..config import APP_TITLE
from ..security import Vault, VaultError, format_code
from .base_window import FramelessWindow
from .style import QSS
from .widgets import _shadow, make_logo_pixmap

MIN_PASSWORD_LEN = 8
MAX_FAILS = 5
LOCK_SECONDS = 30


class RecoveryDialog(QDialog):
    """展示恢复码，强制确认已保存。"""

    def __init__(self, code: str, parent=None):
        super().__init__(parent)
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.Dialog)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setStyleSheet(QSS)
        self.setModal(True)
        self.setFixedSize(540, 416)
        self._code = code
        self._build()

    def _build(self) -> None:
        outer = QVBoxLayout(self)
        outer.setContentsMargins(16, 16, 16, 16)

        card = QFrame()
        card.setObjectName("Root")
        _shadow(card, blur=40, dy=12, alpha=70)
        outer.addWidget(card)

        lay = QVBoxLayout(card)
        lay.setContentsMargins(30, 26, 30, 24)
        lay.setSpacing(14)

        title = QLabel("请保存恢复码")
        title.setObjectName("DialogTitle")
        lay.addWidget(title)

        tip = QLabel(
            "恢复码是忘记登录密码时唯一的找回方式，只显示这一次。\n"
            "请抄写到纸上，或截图后保存到安全的位置。"
        )
        tip.setObjectName("NoteText")
        tip.setWordWrap(True)
        lay.addWidget(tip)

        code_label = QLabel(format_code(self._code))
        code_label.setObjectName("RecoveryCode")
        code_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        code_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        lay.addWidget(code_label)

        copy_row = QHBoxLayout()
        copy_row.addStretch(1)
        copy_btn = QPushButton("复制恢复码")
        copy_btn.setObjectName("Ghost")
        copy_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        copy_btn.clicked.connect(self._copy)
        copy_row.addWidget(copy_btn)
        lay.addLayout(copy_row)

        self._hint = QLabel("")
        self._hint.setObjectName("Link")
        self._hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(self._hint)

        lay.addStretch(1)

        self.check = QCheckBox("我已抄写或保存恢复码，并确认丢失后无法找回")
        self.check.stateChanged.connect(self._on_check)
        lay.addWidget(self.check)

        self.ok = QPushButton("已保存，进入软件")
        self.ok.setObjectName("Primary")
        self.ok.setFixedHeight(46)
        self.ok.setCursor(Qt.CursorShape.PointingHandCursor)
        self.ok.setEnabled(False)
        self.ok.clicked.connect(self.accept)
        lay.addWidget(self.ok)

    def _copy(self) -> None:
        QApplication.clipboard().setText(format_code(self._code))
        self._hint.setText("已复制到剪贴板")

    def _on_check(self) -> None:
        self.ok.setEnabled(self.check.isChecked())

    def accept(self) -> None:  # noqa: D401
        if not self.check.isChecked():
            return
        super().accept()

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape:
            return
        super().keyPressEvent(event)


class LoginWindow(FramelessWindow):
    unlocked = pyqtSignal(str)

    def __init__(self, vault_dir):
        super().__init__(
            APP_TITLE, "本地加密，数据不出这台电脑",
            width=470, height=604, maximizable=False, minimizable=True, fixed=True,
        )
        self.vault = Vault(vault_dir)
        self._mode = "login" if self.vault.exists() else "setup"
        self._fail_count = 0
        self._lock_timer = QTimer(self)
        self._lock_timer.timeout.connect(self._tick_lock)
        self._lock_left = 0
        self._build()
        self._apply_mode()

    # ------------------------------------------------------------ 界面
    def _build(self) -> None:
        lay = self.body_layout
        lay.setSpacing(10)
        lay.addSpacing(4)

        logo = QLabel()
        logo.setPixmap(make_logo_pixmap(60))
        logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(logo)

        title = QLabel("视力数据体检助手")
        title.setObjectName("Hero")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(title)

        self.sub = QLabel("首次使用，请设置登录密码")
        self.sub.setObjectName("HeroSub")
        self.sub.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(self.sub)

        lay.addSpacing(8)

        self.f_code, self.e_code = self._field("恢复码", "24 位数字，可带横线")
        self.f_pwd1, self.e_pwd1 = self._field(
            "登录密码", f"至少 {MIN_PASSWORD_LEN} 位", password=True
        )
        self.f_pwd2, self.e_pwd2 = self._field("确认密码", "再次输入密码", password=True)
        lay.addWidget(self.f_code)
        lay.addWidget(self.f_pwd1)
        lay.addWidget(self.f_pwd2)

        self.error = QLabel("")
        self.error.setObjectName("ErrorText")
        self.error.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.error.setWordWrap(True)
        self.error.hide()
        lay.addWidget(self.error)

        lay.addStretch(1)

        self.btn = QPushButton("创建并进入")
        self.btn.setObjectName("Primary")
        self.btn.setFixedHeight(48)
        self.btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn.clicked.connect(self._submit)
        lay.addWidget(self.btn)

        links = QHBoxLayout()
        links.addStretch(1)
        self.link_forgot = QPushButton("忘记密码？")
        self.link_forgot.setObjectName("Link")
        self.link_forgot.setCursor(Qt.CursorShape.PointingHandCursor)
        self.link_forgot.clicked.connect(self._to_recovery)
        links.addWidget(self.link_forgot)

        self.link_back = QPushButton("返回登录")
        self.link_back.setObjectName("Link")
        self.link_back.setCursor(Qt.CursorShape.PointingHandCursor)
        self.link_back.clicked.connect(self._to_login)
        links.addWidget(self.link_back)
        links.addStretch(1)
        lay.addLayout(links)

        for editor in (self.e_code, self.e_pwd1, self.e_pwd2):
            editor.returnPressed.connect(self._submit)

    def _field(self, label: str, placeholder: str, password: bool = False):
        box = QWidget()
        v = QVBoxLayout(box)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(5)
        lb = QLabel(label)
        lb.setObjectName("FieldLabel")
        editor = QLineEdit()
        editor.setPlaceholderText(placeholder)
        editor.setFixedHeight(42)
        if password:
            editor.setEchoMode(QLineEdit.EchoMode.Password)
        v.addWidget(lb)
        v.addWidget(editor)
        return box, editor

    # ------------------------------------------------------------ 模式
    def _apply_mode(self) -> None:
        setup = self._mode == "setup"
        recovery = self._mode == "recovery"

        self.f_code.setVisible(recovery)
        self.f_pwd2.setVisible(setup or recovery)
        self.link_forgot.setVisible(self._mode == "login")
        self.link_back.setVisible(recovery)

        if setup:
            self.sub.setText("首次使用，请设置登录密码")
            self.btn.setText("创建并进入")
            self.e_pwd1.setPlaceholderText(f"至少 {MIN_PASSWORD_LEN} 位")
            self.titlebar.subtitle.setText("本地加密，数据不出这台电脑")
        elif recovery:
            self.sub.setText("输入恢复码并设置新密码")
            self.btn.setText("用恢复码重设密码")
            self.e_pwd1.setPlaceholderText(f"新密码，至少 {MIN_PASSWORD_LEN} 位")
        else:
            self.sub.setText("请输入登录密码")
            self.btn.setText("登录")
            self.e_pwd1.setPlaceholderText("请输入密码")

        self._clear_inputs()
        (self.e_code if recovery else self.e_pwd1).setFocus()

    def _clear_inputs(self) -> None:
        for editor in (self.e_code, self.e_pwd1, self.e_pwd2):
            editor.clear()
        self.error.hide()

    def _to_recovery(self) -> None:
        self._mode = "recovery"
        self._apply_mode()

    def _to_login(self) -> None:
        self._mode = "login"
        self._apply_mode()

    # ------------------------------------------------------------ 提交
    def _err(self, message: str) -> None:
        self.error.setText(message)
        self.error.show()

    def show_error(self, message: str) -> None:
        self._err(message)

    def _submit(self) -> None:
        if not self.btn.isEnabled():
            return
        self.error.hide()

        if self._mode == "setup":
            self._do_setup()
        elif self._mode == "recovery":
            self._do_recovery()
        else:
            self._do_login()

    def _do_setup(self) -> None:
        pwd = self.e_pwd1.text()
        confirm = self.e_pwd2.text()
        if len(pwd) < MIN_PASSWORD_LEN:
            self._err(f"密码至少 {MIN_PASSWORD_LEN} 位")
            return
        if pwd != confirm:
            self._err("两次输入的密码不一致")
            return
        try:
            key, code = self.vault.create(pwd)
        except Exception as exc:  # noqa: BLE001
            self._err(f"创建失败：{exc}")
            return

        dialog = RecoveryDialog(code, self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            self._err("请先保存恢复码再进入软件")
            return
        self._enter(key)

    def _do_login(self) -> None:
        pwd = self.e_pwd1.text()
        if not pwd:
            self._err("请输入密码")
            return
        try:
            key = self.vault.unlock(pwd)
        except VaultError as exc:
            self._fail_count += 1
            left = MAX_FAILS - self._fail_count
            self._err(str(exc) if left > 0 else "密码错误次数过多，请稍后重试")
            if self._fail_count >= MAX_FAILS:
                self._start_lock()
            return
        self._fail_count = 0
        self._enter(key)

    def _do_recovery(self) -> None:
        code = self.e_code.text()
        pwd = self.e_pwd1.text()
        confirm = self.e_pwd2.text()
        if not code.strip():
            self._err("请输入恢复码")
            return
        if len(pwd) < MIN_PASSWORD_LEN:
            self._err(f"新密码至少 {MIN_PASSWORD_LEN} 位")
            return
        if pwd != confirm:
            self._err("两次输入的密码不一致")
            return
        try:
            key = self.vault.reset_password(code, pwd)
        except VaultError as exc:
            self._err(str(exc))
            return
        self._enter(key)

    def _enter(self, key: str) -> None:
        self.unlocked.emit(key)
        self.close()

    # ------------------------------------------------------------ 失败锁定
    def _start_lock(self) -> None:
        self._lock_left = LOCK_SECONDS
        self.btn.setEnabled(False)
        self._lock_timer.start(1000)
        self._tick_lock()

    def _tick_lock(self) -> None:
        if self._lock_left <= 0:
            self._lock_timer.stop()
            self.btn.setEnabled(True)
            self.btn.setText(
                "创建并进入" if self._mode == "setup"
                else "用恢复码重设密码" if self._mode == "recovery"
                else "登录"
            )
            self.error.hide()
            return
        self.btn.setText(f"请等待 {self._lock_left} 秒")
        self._lock_left -= 1


class ChangePasswordDialog(QDialog):
    """修改登录密码（需要旧密码）。"""

    def __init__(self, vault: Vault, parent=None):
        super().__init__(parent)
        self.vault = vault
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.Dialog)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setStyleSheet(QSS)
        self.setModal(True)
        self.setFixedSize(480, 452)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(16, 16, 16, 16)
        card = QFrame()
        card.setObjectName("Root")
        _shadow(card, blur=40, dy=12, alpha=70)
        outer.addWidget(card)

        lay = QVBoxLayout(card)
        lay.setContentsMargins(28, 24, 28, 22)
        lay.setSpacing(10)

        title = QLabel("变更登录密码")
        title.setObjectName("DialogTitle")
        lay.addWidget(title)

        tip = QLabel("恢复码不受影响，仍然有效。")
        tip.setObjectName("NoteText")
        lay.addWidget(tip)

        lay.addWidget(self._label("当前密码"))
        self.old = QLineEdit()
        self.old.setEchoMode(QLineEdit.EchoMode.Password)
        self.old.setFixedHeight(40)
        lay.addWidget(self.old)

        lay.addWidget(self._label("新密码"))
        self.new1 = QLineEdit()
        self.new1.setEchoMode(QLineEdit.EchoMode.Password)
        self.new1.setFixedHeight(40)
        lay.addWidget(self.new1)

        lay.addWidget(self._label("确认新密码"))
        self.new2 = QLineEdit()
        self.new2.setEchoMode(QLineEdit.EchoMode.Password)
        self.new2.setFixedHeight(40)
        lay.addWidget(self.new2)

        self.error = QLabel("")
        self.error.setObjectName("ErrorText")
        self.error.setWordWrap(True)
        lay.addWidget(self.error)

        lay.addStretch(1)

        row = QHBoxLayout()
        row.addStretch(1)
        cancel = QPushButton("取消")
        cancel.setObjectName("Ghost")
        cancel.setFixedHeight(40)
        cancel.clicked.connect(self.reject)
        row.addWidget(cancel)

        self.ok = QPushButton("保存")
        self.ok.setObjectName("Primary")
        self.ok.setFixedHeight(42)
        self.ok.setMinimumWidth(110)
        self.ok.clicked.connect(self._submit)
        row.addWidget(self.ok)
        lay.addLayout(row)

    def _label(self, text: str) -> QLabel:
        label = QLabel(text)
        label.setObjectName("FieldLabel")
        return label

    def _submit(self) -> None:
        old, new1, new2 = self.old.text(), self.new1.text(), self.new2.text()
        if not old:
            self.error.setText("请输入当前密码")
            return
        if len(new1) < MIN_PASSWORD_LEN:
            self.error.setText(f"新密码至少 {MIN_PASSWORD_LEN} 位")
            return
        if new1 != new2:
            self.error.setText("两次输入的新密码不一致")
            return
        try:
            self.vault.change_password(old, new1)
        except VaultError as exc:
            self.error.setText(str(exc))
            return
        self.accept()
