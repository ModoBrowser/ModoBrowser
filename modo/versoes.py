"""Regras de atualização sem dependência do Qt (fáceis de testar).

O MODO pergunta ao GitHub qual é a versão mais recente, escolhe o instalador
certo para o sistema e confere a impressão digital (SHA-256) antes de instalar.
"""

import hashlib
import itertools
from pathlib import Path

REPO = "ModoBrowser/ModoBrowser"
API_LATEST = f"https://api.github.com/repos/{REPO}/releases/latest"
RELEASES_PAGE = f"https://github.com/{REPO}/releases/latest"
SUMS_NAME = "SHA256SUMS.txt"
CHECK_INTERVAL = 24 * 3600  # no máximo uma verificação automática por dia


def parse_version(tag: str) -> tuple[int, int, int]:
    """'v0.1.10' -> (0, 1, 10). Partes estranhas valem 0."""
    parts = []
    for piece in tag.strip().lstrip("vV").split(".")[:3]:
        digits = "".join(itertools.takewhile(str.isdigit, piece))
        parts.append(int(digits) if digits else 0)
    while len(parts) < 3:
        parts.append(0)
    return tuple(parts)


def is_newer(latest: str, current: str) -> bool:
    return parse_version(latest) > parse_version(current)


def asset_name(system: str, machine: str, translated: bool = False) -> str:
    """Nome do instalador para este computador.

    system: platform.system(); machine: platform.machine();
    translated: True num Mac com chip M rodando a versão Intel pelo Rosetta.
    """
    if system == "Windows":
        return "MODO-Setup-windows.exe"
    if system == "Darwin":
        apple_chip = machine.lower() in ("arm64", "aarch64") or translated
        return "MODO-macos-arm64.dmg" if apple_chip else "MODO-macos-x86_64.dmg"
    return "MODO-linux.tar.gz"


def fallback_asset(name: str) -> str | None:
    """Alternativa quando o arquivo ideal não saiu numa versão.

    A versão Intel do Mac roda também nos Macs com chip M (pelo Rosetta).
    """
    return "MODO-macos-x86_64.dmg" if name == "MODO-macos-arm64.dmg" else None


def can_auto_install(system: str, frozen: bool) -> bool:
    """Só o Windows instala sozinho, e só no app instalado (não rodando do código)."""
    return system == "Windows" and frozen


def find_asset(release: dict, name: str) -> str | None:
    for asset in release.get("assets", []):
        if asset.get("name") == name:
            return asset.get("browser_download_url")
    return None


def parse_sums(text: str) -> dict[str, str]:
    """Lê um SHA256SUMS.txt ('<hash>  <arquivo>' por linha) em {arquivo: hash}."""
    sums = {}
    for line in text.splitlines():
        parts = line.strip().split(None, 1)
        if len(parts) == 2 and len(parts[0]) == 64:
            sums[parts[1].lstrip("*").strip()] = parts[0].lower()
    return sums


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def should_check(last_check: float, now: float, enabled: bool, force: bool = False) -> bool:
    if force:
        return True
    return enabled and now - last_check >= CHECK_INTERVAL
