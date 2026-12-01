"""Funções auxiliares sem dependência do Qt (fáceis de testar)."""

import unicodedata
from urllib.parse import quote_plus, urlparse


def to_url(text: str, search_url: str) -> str | None:
    """Transforma o que a pessoa digitou em um endereço ou em uma busca."""
    t = text.strip()
    if not t:
        return None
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
