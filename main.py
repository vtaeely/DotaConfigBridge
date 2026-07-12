from __future__ import annotations

import sys
import traceback

from PyQt6.QtWidgets import QApplication, QMessageBox

from app.constants import APP_NAME
from app.ui.main_window import MainWindow
from app.ui.styles import APP_STYLE


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setStyleSheet(APP_STYLE)

    try:
        window = MainWindow()
        window.show()
        return app.exec()
    except Exception:
        details = traceback.format_exc()
        QMessageBox.critical(None, APP_NAME, f"Не удалось запустить программу.\n\n{details}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
