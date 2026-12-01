"""Ponto de entrada: python main.py [endereço opcional]"""

import sys

from PyQt6.QtGui import QIcon
from PyQt6.QtWidgets import QApplication

from foco import ASSETS
from foco.styles import STYLE
from foco.window import MainWindow


def main() -> int:
    if sys.platform == "win32":
        # Faz o Windows mostrar o ícone do Foco na barra de tarefas.
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("Foco.Navegador")
        except Exception:
            pass

    app = QApplication(sys.argv)
    app.setApplicationName("Foco")
    app.setOrganizationName("Foco")
    app.setDesktopFileName("foco")
    app.setWindowIcon(QIcon(str(ASSETS / "icon.png")))
    app.setStyleSheet(STYLE)

    # Permite abrir um link direto: Foco https://exemplo.com
    args = [a for a in app.arguments()[1:] if not a.startswith("-")]
    window = MainWindow(start_url=args[0] if args else None)
    window.resize(1280, 820)
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
