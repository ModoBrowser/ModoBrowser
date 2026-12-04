"""Trazer favoritos e senhas de outro navegador.

Favoritos: lidos direto do arquivo "Bookmarks" do Chrome, Edge, Brave ou Chromium (só leitura).
Senhas: o Chrome as guarda criptografadas e não deixa outros programas lerem. O caminho seguro
é a pessoa exportar um .csv pelo próprio Chrome e o MODO importar esse arquivo.
"""

from __future__ import annotations

import csv
import io
import json
import os
import sys
from pathlib import Path

# (nome, pasta de dados por sistema)
_BROWSERS = {
    "win32": [("Chrome", "Google/Chrome/User Data"), ("Edge", "Microsoft/Edge/User Data"),
              ("Brave", "BraveSoftware/Brave-Browser/User Data"), ("Chromium", "Chromium/User Data")],
    "darwin": [("Chrome", "Google/Chrome"), ("Edge", "Microsoft Edge"),
               ("Brave", "BraveSoftware/Brave-Browser"), ("Chromium", "Chromium")],
    "linux": [("Chrome", "google-chrome"), ("Edge", "microsoft-edge"),
              ("Brave", "BraveSoftware/Brave-Browser"), ("Chromium", "chromium")],
}

ROOT_NAMES = {"bookmark_bar": "Barra de favoritos", "other": "Outros favoritos", "synced": "Favoritos do celular"}


def _base_dir(platform: str) -> Path:
    if platform == "win32":
        return Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData/Local"))
    if platform == "darwin":
        return Path.home() / "Library/Application Support"
    return Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config"))


def find_browser_profiles(base: Path | None = None, platform: str | None = None) -> list[dict]:
    """Perfis de navegadores baseados no Chromium que têm favoritos.

    [{'navegador': 'Chrome', 'perfil': 'Pessoa 1', 'arquivo': Path(.../Bookmarks), 'total': 42}]
    """
    platform = platform or ("linux" if sys.platform.startswith("linux") else sys.platform)
    base = base or _base_dir(platform)
    found = []
    for browser, rel in _BROWSERS.get(platform, []):
        root = base / rel
        if not root.is_dir():
            continue
        names = _profile_names(root)
        for folder in sorted(root.iterdir()):
            bookmarks = folder / "Bookmarks"
            if folder.is_dir() and bookmarks.is_file():
                try:
                    total = len(read_bookmarks(bookmarks))
                except (OSError, ValueError):
                    continue
                if total:
                    found.append({"navegador": browser, "perfil": names.get(folder.name, folder.name),
                                  "arquivo": bookmarks, "total": total})
    return found


def _profile_names(root: Path) -> dict:
    try:
        info = json.loads((root / "Local State").read_text(encoding="utf-8"))["profile"]["info_cache"]
        return {k: v.get("name") or k for k, v in info.items()}
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return {}


def read_bookmarks(path: Path) -> list[dict]:
    """[{'titulo', 'url', 'pasta'}], na ordem do navegador. Só endereços http(s)."""
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    items: list[dict] = []

    def walk(node: dict, trail: list[str]) -> None:
        if node.get("type") == "url":
            url = str(node.get("url", ""))
            if url.startswith(("http://", "https://")):
                items.append({"titulo": str(node.get("name") or url)[:300], "url": url,
                              "pasta": " / ".join(trail)})
        for child in node.get("children", []) or []:
            sub = trail + [str(child.get("name", ""))] if child.get("type") == "folder" else trail
            walk(child, sub)

    for key, node in (data.get("roots") or {}).items():
        if isinstance(node, dict):
            walk(node, [ROOT_NAMES.get(key, str(node.get("name") or key))])
    return items


# --- Senhas (arquivo .csv exportado pelo navegador) ---------------------------
_ALIASES = {
    "url": ("url", "login_uri", "website", "site", "origin"),
    "usuario": ("username", "login_username", "user", "login", "usuario", "usuário"),
    "senha": ("password", "login_password", "senha"),
    "nome": ("name", "title", "nome"),
}


def parse_passwords_csv(text: str) -> list[dict]:
    """Lê o .csv do Chrome, Edge, Firefox ou Bitwarden: [{'url', 'usuario', 'senha', 'nome'}]."""
    text = text.lstrip("﻿")
    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames:
        return []
    lower = {name.strip().lower(): name for name in reader.fieldnames if name}
    columns = {}
    for field, aliases in _ALIASES.items():
        columns[field] = next((lower[a] for a in aliases if a in lower), None)
    if not columns["url"] or not columns["senha"]:
        raise ValueError("Este arquivo não parece uma exportação de senhas (faltam as colunas url e password).")
    rows = []
    for row in reader:
        url = (row.get(columns["url"]) or "").strip()
        password = row.get(columns["senha"]) or ""
        if not url.startswith(("http://", "https://")) or not password:
            continue  # ex.: senhas de apps Android
        rows.append({"url": url, "senha": password,
                     "usuario": (row.get(columns["usuario"]) or "").strip() if columns["usuario"] else "",
                     "nome": (row.get(columns["nome"]) or "").strip() if columns["nome"] else ""})
    return rows
