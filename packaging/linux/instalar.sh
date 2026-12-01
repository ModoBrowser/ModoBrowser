#!/bin/sh
# Instala o Foco só para o seu usuário (não precisa de sudo).
set -e
SRC="$(cd "$(dirname "$0")" && pwd)"
DEST="$HOME/.local/opt/Foco"

mkdir -p "$HOME/.local/opt" "$HOME/.local/bin" "$HOME/.local/share/applications"
if [ "$SRC" != "$DEST" ]; then
    rm -rf "$DEST"
    cp -r "$SRC" "$DEST"
fi
ln -sf "$DEST/Foco" "$HOME/.local/bin/foco"
sed "s|@DEST@|$DEST|g" "$DEST/foco.desktop" > "$HOME/.local/share/applications/foco.desktop"
command -v update-desktop-database >/dev/null 2>&1 && update-desktop-database "$HOME/.local/share/applications" || true

echo "Foco instalado em $DEST"
echo "Procure por 'Foco' no menu de aplicativos ou rode: foco"
