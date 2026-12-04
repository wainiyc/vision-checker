"""无边框窗口基类：圆角容器 + 阴影 + 自定义标题栏。"""
from __future__ import annotations

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QFrame, QMainWindow, QVBoxLayout, QWidget

from .style import QSS
from .widgets import TitleBar, _shadow, make_app_icon


class FramelessWindow(QMainWindow):
    def __init__(self, title: str, subtitle: str = "", width: int = 920,
                 height: int = 640, maximizable: bool = True,
                 minimizable: bool = True, fixed: bool = False):
        super().__init__()
        self.setWindowTitle(title)
        self.setWindowIcon(make_app_icon())
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.Window)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setStyleSheet(QSS)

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
        self._maximizable = maximizable

        inner = QVBoxLayout(root)
        inner.setContentsMargins(0, 0, 0, 0)
        inner.setSpacing(0)

        self.titlebar = TitleBar(
            title, subtitle,
            show_minimize=minimizable,
            show_maximize=maximizable,
        )
        self.titlebar.minimize_requested.connect(self.showMinimized)
        self.titlebar.maximize_requested.connect(self.toggle_max)
        self.titlebar.close_requested.connect(self.close)
        inner.addWidget(self.titlebar)

        body = QWidget()
        inner.addWidget(body, 1)
        self.body_layout = QVBoxLayout(body)
        self.body_layout.setContentsMargins(32, 4, 32, 24)
        self.body_layout.setSpacing(14)

        if fixed:
            self.setFixedSize(width, height)
        else:
            self.resize(width, height)
            self.setMinimumSize(int(width * 0.86), int(height * 0.86))

        self.center_on_screen()

    # ------------------------------------------------------------ 行为
    def center_on_screen(self) -> None:
        screen = self.screen()
        if screen is None:
            return
        geo = self.frameGeometry()
        geo.moveCenter(screen.availableGeometry().center())
        self.move(geo.topLeft())

    def toggle_max(self) -> None:
        if not self._maximizable:
            return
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
