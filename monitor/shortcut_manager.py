"""快捷键管理器：封装 QShortcut 生命周期与空格暂停的输入框焦点保护。"""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import QObject, Qt
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QAbstractSpinBox,
    QApplication,
    QComboBox,
    QLineEdit,
    QPlainTextEdit,
    QTextEdit,
    QWidget,
)

SPACE = QKeySequence(Qt.Key.Key_Space)


def wants_space(widget: QWidget | None) -> bool:
    """焦点在可输入控件里时，空格应作为字符输入，不能触发暂停。"""

    while widget is not None:
        if isinstance(widget, (QLineEdit, QTextEdit, QPlainTextEdit, QAbstractSpinBox)):
            return True
        if isinstance(widget, QComboBox) and widget.isEditable():
            return True
        widget = widget.parentWidget()
    return False


class ShortcutManager(QObject):
    def __init__(self, window: QWidget, slots: dict[str, Callable[[], None]]):
        super().__init__(window)
        self._window = window
        self._slots = slots
        self._shortcuts: dict[str, QShortcut] = {}
        self._keys: dict[str, str] = {}
        self._space_pause: QShortcut | None = None

    def install_space_pause(self) -> None:
        """空格固定用于暂停，且带输入框焦点判断；其它键由 apply 创建。"""

        self._space_pause = QShortcut(SPACE, self._window)
        self._space_pause.setContext(Qt.ShortcutContext.WindowShortcut)
        slot = self._slots.get("pause")
        if slot is not None:
            self._space_pause.activated.connect(slot)
        app = QApplication.instance()
        if app is not None:
            app.focusChanged.connect(self._sync_space_pause)
        self._sync_space_pause()

    def apply(self, mapping: dict[str, str]) -> None:
        for shortcut in self._shortcuts.values():
            shortcut.setEnabled(False)
            shortcut.deleteLater()
        self._shortcuts.clear()
        self._keys = dict(mapping)
        for key, sequence in self._keys.items():
            slot = self._slots.get(key)
            if slot is None or not sequence:
                continue
            keys = QKeySequence(sequence)
            if keys.isEmpty() or keys == SPACE:
                # 空格统一交给 _space_pause 处理，避免输入框内误触发。
                continue
            shortcut = QShortcut(keys, self._window)
            shortcut.setContext(Qt.ShortcutContext.WindowShortcut)
            shortcut.activated.connect(slot)
            self._shortcuts[key] = shortcut
        self._sync_space_pause()

    def keys(self) -> dict[str, str]:
        return dict(self._keys)

    def _sync_space_pause(self, *_args) -> None:
        if self._space_pause is None:
            return
        focus = QApplication.focusWidget()
        self._space_pause.setEnabled(not wants_space(focus))
