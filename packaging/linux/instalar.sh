#!/bin/sh
# Instala o MODO só para o seu usuário (não precisa de sudo).
set -e
SRC="$(cd "$(dirname "$0")" && pwd)"
DEST="$HOME/.local/opt/MODO"

mkdir -p "$HOME/.local/opt" "$HOME/.local/bin" "$HOME/.local/share/applications"
if [ "$SRC" != "$DEST" ]; then
    rm -rf "$DEST"
    cp -r "$SRC" "$DEST"
fi
ln -sf "$DEST/MODO" "$HOME/.local/bin/modo"
sed "s|@DEST@|$DEST|g" "$DEST/modo.desktop" > "$HOME/.local/share/applications/modo.desktop"
command -v update-desktop-database >/dev/null 2>&1 && update-desktop-database "$HOME/.local/share/applications" || true

echo "MODO instalado em $DEST"
echo "Procure por 'MODO' no menu de aplicativos ou rode: modo"
