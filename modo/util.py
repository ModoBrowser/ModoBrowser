"""Funções auxiliares sem dependência do Qt (fáceis de testar)."""

import unicodedata
from urllib.parse import quote_plus, urlparse


def shortcut_url(text: str, shortcuts: dict[str, str]) -> str | None:
    """Atalhos de busca: 'w foco' -> busca 'foco' na Wikipédia (se 'w' estiver definido)."""
    key, _, rest = text.strip().partition(" ")
    template = shortcuts.get(key.lower()) if rest.strip() else None
    if not template:
        return None
    q = quote_plus(rest.strip())
    return template.replace("%s", q) if "%s" in template else template + q


def to_url(text: str, search_url: str, shortcuts: dict[str, str] | None = None) -> str | None:
    """Transforma o que a pessoa digitou em um endereço, um atalho de busca ou uma busca."""
    t = text.strip()
    if not t:
        return None
    via_shortcut = shortcut_url(t, shortcuts or {})
    if via_shortcut:
        return via_shortcut
    if t.startswith(("http://", "https://", "file://", "about:")):
        return t
    if " " not in t and ("." in t or t.startswith("localhost")):
        return "https://" + t
    return search_url + quote_plus(t)


def host_of(url: str) -> str:
    """Domínio sem o 'www.' inicial."""
    host = (urlparse(url).hostname or "").lower()
    return host[4:] if host.startswith("www.") else host


def matched_domain(host: str, domains: list[str]) -> str | None:
    """Retorna o item da lista que cobre esse domínio (ou um subdomínio dele)."""
    host = host.lower()
    for d in domains:
        d = d.lower().strip()
        if d.startswith("www."):
            d = d[4:]
        if d and (host == d or host.endswith("." + d)):
            return d
    return None


def is_listed(host: str, domains: list[str]) -> bool:
    return matched_domain(host, domains) is not None


def fmt_clock(seconds: float) -> str:
    """Cronômetro em mm:ss (ou h:mm:ss acima de uma hora)."""
    total = max(0, int(seconds))
    h, rest = divmod(total, 3600)
    m, s = divmod(rest, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m:02d}:{s:02d}"


def fmt_duration(seconds: float) -> str:
    """Duração legível: '45 s', '12 min', '1 h 05 min'."""
    total = int(seconds)
    if total < 60:
        return f"{total} s"
    minutes = total // 60
    if minutes < 60:
        return f"{minutes} min"
    return f"{minutes // 60} h {minutes % 60:02d} min"


def normalize(text: str) -> str:
    """Minúsculas e sem acentos, para a busca da barra de comandos."""
    decomposed = unicodedata.normalize("NFD", text.lower())
    return "".join(c for c in decomposed if unicodedata.category(c) != "Mn")


def parse_sites(text: str) -> list[str]:
    """'docs.google.com, https://github.com/x  wikipedia.org' -> ['docs.google.com', 'github.com', 'wikipedia.org']."""
    out = []
    for piece in text.replace(";", ",").replace("\n", ",").replace(" ", ",").split(","):
        piece = piece.strip().lower()
        if not piece:
            continue
        host = host_of(piece if "://" in piece else "https://" + piece)
        if host and "." in host and host not in out:
            out.append(host)
    return out


def unique_name(existing: set[str], name: str) -> str:
    """'relatorio.pdf' -> 'relatorio (1).pdf' se já existir na pasta."""
    name = name.replace("/", "_").replace("\\", "_").strip() or "download"
    if name not in existing:
        return name
    stem, dot, ext = name.rpartition(".")
    if not dot or not stem:
        stem, ext, dot = name, "", ""
    i = 1
    while f"{stem} ({i}){dot}{ext}" in existing:
        i += 1
    return f"{stem} ({i}){dot}{ext}"
