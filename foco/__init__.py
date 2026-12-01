"""Foco: um navegador feito para fazer uma coisa de cada vez."""

from pathlib import Path

__version__ = "0.1.0"

# Funciona tanto rodando o código quanto no executável gerado pelo PyInstaller.
ASSETS = Path(__file__).resolve().parent / "assets"
