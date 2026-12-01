#!/usr/bin/env bash
# Gera o Foco para macOS: dist/Foco.app e dist/Foco-macos.dmg
# O app gerado roda na mesma arquitetura do Mac que o gerou (Apple Silicon ou Intel).
set -euo pipefail
cd "$(dirname "$0")/.."

PYTHON="${PYTHON:-python3}"
command -v "$PYTHON" >/dev/null || { echo "Python 3 não encontrado. Instale em https://www.python.org/downloads/"; exit 1; }

echo "[1/5] Criando ambiente virtual..."
"$PYTHON" -m venv .venv-build
source .venv-build/bin/activate

echo "[2/5] Instalando dependências..."
python -m pip install --upgrade pip >/dev/null
pip install -r requirements.txt -r requirements-build.txt

echo "[3/5] Rodando testes..."
python -m unittest

echo "[4/5] Gerando o aplicativo..."
pyinstaller --noconfirm --clean foco.spec

echo "[5/5] Criando o .dmg..."
STAGE="$(mktemp -d)"
cp -R dist/Foco.app "$STAGE/"
ln -s /Applications "$STAGE/Aplicativos"
rm -f dist/Foco-macos.dmg
hdiutil create -volname "Foco" -srcfolder "$STAGE" -ov -format UDZO dist/Foco-macos.dmg >/dev/null
rm -rf "$STAGE"

echo
echo "Pronto!"
echo "  Aplicativo: dist/Foco.app"
echo "  Instalador: dist/Foco-macos.dmg ($(uname -m))"
