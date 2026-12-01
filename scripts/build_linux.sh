#!/usr/bin/env bash
# Gera o MODO para Linux: dist/MODO/MODO e dist/MODO-linux.tar.gz
set -euo pipefail
cd "$(dirname "$0")/.."

PYTHON="${PYTHON:-python3}"
command -v "$PYTHON" >/dev/null || { echo "Python 3 não encontrado (ex.: sudo apt install python3 python3-venv)"; exit 1; }

echo "[1/5] Criando ambiente virtual..."
"$PYTHON" -m venv .venv-build
source .venv-build/bin/activate

echo "[2/5] Instalando dependências..."
python -m pip install --upgrade pip >/dev/null
pip install -r requirements.txt -r requirements-build.txt

echo "[3/5] Rodando testes..."
python -m unittest

echo "[4/5] Gerando o executável..."
pyinstaller --noconfirm --clean modo.spec

echo "[5/5] Montando o pacote..."
cp modo/assets/icon.png dist/MODO/modo.png
cp packaging/linux/modo.desktop dist/MODO/modo.desktop
cp packaging/linux/instalar.sh dist/MODO/instalar.sh
chmod +x dist/MODO/instalar.sh dist/MODO/MODO
tar -czf dist/MODO-linux.tar.gz -C dist MODO

echo
echo "Pronto!"
echo "  Programa: dist/MODO/MODO"
echo "  Pacote:   dist/MODO-linux.tar.gz"
