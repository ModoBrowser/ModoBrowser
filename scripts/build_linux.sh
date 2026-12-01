#!/usr/bin/env bash
# Gera o Foco para Linux: dist/Foco/Foco e dist/Foco-linux.tar.gz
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
pyinstaller --noconfirm --clean foco.spec

echo "[5/5] Montando o pacote..."
cp foco/assets/icon.png dist/Foco/foco.png
cp packaging/linux/foco.desktop dist/Foco/foco.desktop
cp packaging/linux/instalar.sh dist/Foco/instalar.sh
chmod +x dist/Foco/instalar.sh dist/Foco/Foco
tar -czf dist/Foco-linux.tar.gz -C dist Foco

echo
echo "Pronto!"
echo "  Programa: dist/Foco/Foco"
echo "  Pacote:   dist/Foco-linux.tar.gz"
