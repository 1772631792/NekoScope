"""启动入口：python main.py"""

import logging
import os
import sys
import traceback
from logging.handlers import RotatingFileHandler
from pathlib import Path
from types import TracebackType

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication

from monitor.icons import app_icon
from monitor.main_window import MainWindow
from monitor.theme import Theme


def _install_crash_log() -> None:
    """未捕获异常写入轮转日志，避免现场崩溃后没有线索或日志无限增长。"""

    logger = logging.getLogger("NekoScope.crash")
    logger.setLevel(logging.ERROR)
    if not logger.handlers:
        try:
            folder = Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "NekoScope"
            folder.mkdir(parents=True, exist_ok=True)
            handler = RotatingFileHandler(
                folder / "crash.log", maxBytes=1024 * 1024, backupCount=3, encoding="utf-8"
            )
            handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
            logger.addHandler(handler)
        except OSError:
            pass

    def hook(
        exc_type: type[BaseException],
        exc: BaseException,
        tb: TracebackType | None,
    ) -> None:
        text = "".join(traceback.format_exception(exc_type, exc, tb)).strip()
        logger.error("%s: %s\n%s", exc_type.__name__, exc, text)
        sys.__excepthook__(exc_type, exc, tb)

    sys.excepthook = hook


def main() -> None:
    _install_crash_log()
    # 保留 125%/150% 缩放，不做整数量化；配合像素字号与 FullHinting 保持清晰。
    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )
    app = QApplication(sys.argv)
    _ = app.setStyle("Fusion")
    app.setApplicationName("NekoScope")
    app.setApplicationDisplayName("NekoScope")
    app.setOrganizationName("NekoScope")
    app.setFont(Theme.font(13))
    app.setWindowIcon(app_icon())

    window = MainWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
