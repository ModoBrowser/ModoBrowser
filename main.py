"""Ponto de entrada: python main.py [endereço opcional]"""

import os
import sys

from PyQt6.QtGui import QIcon
from PyQt6.QtWidgets import QApplication

from modo import ASSETS
from modo.window import MainWindow


def main() -> int:
    # Rolagem suave e desenho das páginas pela placa de vídeo (antes de o motor iniciar).
    os.environ.setdefault("QTWEBENGINE_CHROMIUM_FLAGS", "--enable-smooth-scrolling --enable-gpu-rasterization")
    if sys.platform == "win32":
        # Faz o Windows mostrar o ícone do MODO na barra de tarefas.
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("MODO.Navegador")
        except Exception:
            pass

    app = QApplication(sys.argv)
    app.setApplicationName("MODO")
    app.setOrganizationName("MODO")
    app.setDesktopFileName("modo")
    app.setWindowIcon(QIcon(str(ASSETS / "icon.png")))

    # Permite abrir um link direto: MODO https://exemplo.com
    args = [a for a in app.arguments()[1:] if not a.startswith("-")]
    window = MainWindow(start_url=args[0] if args else None)
    window.resize(1280, 820)
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
