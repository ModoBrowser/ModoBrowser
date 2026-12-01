"""MODO: um navegador para fazer uma coisa de cada vez."""

from pathlib import Path

__version__ = "0.1.0"

TAGLINE = "Enter your focus mode."
PRINCIPIO = "MODO não controla o que você faz. Ajuda você a escolher como quer usar seu tempo."

# Funciona tanto rodando o código quanto no executável gerado pelo PyInstaller.
ASSETS = Path(__file__).resolve().parent / "assets"
