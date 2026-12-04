"""Configurações e dados salvos em ~/.modo (ou na pasta de MODO_HOME)."""

import json
import os
import re
import shutil
import tempfile
import time
import unicodedata
from pathlib import Path

DEFAULTS = {
    "busca": "https://www.google.com/search?q=",
    "tema": "auto",  # auto, claro, noite ou escuro
    "verificar_atualizacoes": True,  # uma vez por dia, pergunta ao GitHub se há versão nova
    "max_abas": 5,
    "arquivar_apos_horas": 6,
    "minutos_permitidos": 5,
    "bloquear_anuncios": True,
    "bloqueio_excecoes": [],  # sites onde o bloqueador fica desligado
    "pasta_downloads": "",    # vazio: a pasta Downloads do sistema
    "guardar_historico": True,
    "restaurar_abas": True,          # reabre as abas da última vez
    "dormir_abas_minutos": 15,       # abas paradas liberam memória (0 desliga)
    "sugestoes_busca": False,        # envia o que você digita ao buscador para sugerir termos
    "sugestoes_url": "https://suggestqueries.google.com/complete/search?client=firefox&q=",
    "animacoes": True,
    "gestos_touchpad": True,         # deslizar dois dedos para os lados: voltar e avançar
    "leitura_automatica": True,      # durante uma sessão, artigos abrem no modo leitura
    "plugins_ativos": [],            # plugins do MODO ligados (pastas em ~/.modo/plugins)
    "resumo_ia": False,              # resumo de página com IA (Claude). Desligado: o resumo é feito no computador
    "ia_chave": "",                  # chave da API da Anthropic, só usada se resumo_ia estiver ligado
    "ia_modelo": "claude-haiku-5-5",
    "email_sugestoes": "",           # se preenchido, "Enviar sugestão" oferece enviar por e-mail
    "atalhos_busca": {
        "w": "https://pt.wikipedia.org/w/index.php?search=",
        "yt": "https://www.youtube.com/results?search_query=",
        "gh": "https://github.com/search?q=",
        "mapa": "https://www.google.com/maps/search/",
        "tr": "https://translate.google.com/?sl=auto&tl=pt&text=",
    },
    "distracoes": [
        "youtube.com",
        "instagram.com",
        "facebook.com",
        "x.com",
        "twitter.com",
        "tiktok.com",
        "reddit.com",
        "netflix.com",
        "twitch.tv",
        "linkedin.com",
    ],
}


def default_dir() -> Path:
    return Path(os.environ.get("MODO_HOME", Path.home() / ".modo"))


# Perfis -------------------------------------------------------------
# O perfil principal é a própria pasta ~/.modo. Os outros ficam em ~/.modo/perfis/<nome>,
# cada um com logins, histórico, abas e configurações separados.
PROFILE_FILE = "perfil.json"
_SHARED = ("config.json", "estado.json")  # o perfil novo começa com as preferências do principal


def slugify(text: str) -> str:
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-") or "perfil"


def profiles_root() -> Path:
    return default_dir() / "perfis"


def list_profiles() -> list[dict]:
    """[{'nome': 'Trabalho', 'pasta': Path}], em ordem alfabética. Não inclui o principal."""
    root = profiles_root()
    found = []
    if root.is_dir():
        for folder in sorted(root.iterdir()):
            meta = folder / PROFILE_FILE
            if folder.is_dir() and meta.is_file():
                try:
                    name = json.loads(meta.read_text(encoding="utf-8")).get("nome") or folder.name
                except (OSError, json.JSONDecodeError):
                    name = folder.name
                found.append({"nome": str(name), "pasta": folder})
    return sorted(found, key=lambda p: p["nome"].lower())


def create_profile(name: str) -> Path:
    """Cria (ou devolve, se já existir) a pasta de um perfil."""
    name = " ".join(name.split())[:40]
    if not name:
        raise ValueError("O perfil precisa de um nome.")
    for p in list_profiles():
        if p["nome"].lower() == name.lower():
            return p["pasta"]
    root = profiles_root()
    folder = root / slugify(name)
    i = 2
    while folder.exists():
        folder = root / f"{slugify(name)}-{i}"
        i += 1
    folder.mkdir(parents=True)
    for shared in _SHARED:
        if (default_dir() / shared).is_file():
            shutil.copy2(default_dir() / shared, folder / shared)
    (folder / PROFILE_FILE).write_text(json.dumps({"nome": name, "criado": time.time()}, ensure_ascii=False),
                                       encoding="utf-8")
    return folder


def profile_name(directory: Path) -> str:
    """Nome do perfil de uma pasta de dados ('' para o principal)."""
    try:
        return str(json.loads((Path(directory) / PROFILE_FILE).read_text(encoding="utf-8")).get("nome") or "")
    except (OSError, json.JSONDecodeError):
        return ""


def private_dir(source: Path | None = None) -> Path:
    """Pasta temporária para uma janela privada: leva as preferências, não guarda nada.

    É apagada quando a janela fecha.
    """
    source = Path(source) if source else default_dir()
    folder = Path(tempfile.mkdtemp(prefix="modo-privada-"))
    for shared in _SHARED:
        if (source / shared).is_file():
            shutil.copy2(source / shared, folder / shared)
    config_path = folder / "config.json"
    try:
        config = json.loads(config_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        config = {}
    config.update(guardar_historico=False, restaurar_abas=False, verificar_atualizacoes=False,
                  sugestoes_busca=False, plugins_ativos=[])
    config_path.write_text(json.dumps(config, ensure_ascii=False), encoding="utf-8")
    state_path = folder / "estado.json"
    try:  # sessão em andamento fica com a janela de origem
        state = json.loads(state_path.read_text(encoding="utf-8"))
        state.pop("sessao_ativa", None)
        state_path.write_text(json.dumps(state, ensure_ascii=False), encoding="utf-8")
    except (OSError, json.JSONDecodeError):
        pass
    return folder


class Store:
    def __init__(self, directory: Path | None = None):
        self.dir = Path(directory) if directory else default_dir()
        self.dir.mkdir(parents=True, exist_ok=True)
        self.config_path = self.dir / "config.json"
        self.config = {**DEFAULTS, **self._load("config.json", {})}
        if not self.config_path.exists():
            self._save("config.json", self.config)
        self.read_later: list[dict] = self._load("ler_depois.json", [])
        self.history: list[dict] = self._load("historico.json", [])

    # Arquivos ---------------------------------------------------------
    def _load(self, name: str, default):
        path = self.dir / name
        try:
            with open(path, encoding="utf-8") as f:
                return json.load(f)
        except (FileNotFoundError, json.JSONDecodeError):
            return default

    def _save(self, name: str, data) -> None:
        path = self.dir / name
        tmp = path.with_suffix(".tmp")
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        os.replace(tmp, path)

    def save_config(self) -> None:
        self._save("config.json", self.config)

    # Grupos de abas (guardados por intenção) -----------------------
    def groups(self) -> list[dict]:
        return self._load("grupos.json", [])

    def save_group(self, name: str, tabs: list[dict]) -> dict:
        """Guarda (ou substitui) um grupo. tabs = [{'url', 'titulo'}]."""
        name = " ".join(name.split())[:80] or "Sem nome"
        tabs = [{"url": t["url"], "titulo": t.get("titulo") or t["url"]} for t in tabs if t.get("url")]
        groups = [g for g in self.groups() if g["nome"].lower() != name.lower()]
        group = {"nome": name, "abas": tabs, "salvo": time.time()}
        groups.insert(0, group)
        self._save("grupos.json", groups[:30])
        return group

    def remove_group(self, name: str) -> None:
        self._save("grupos.json", [g for g in self.groups() if g["nome"] != name])

    def group(self, name: str) -> dict | None:
        return next((g for g in self.groups() if g["nome"] == name), None)

    # Favoritos -----------------------------------------------------
    def favorites(self) -> list[dict]:
        return self._load("favoritos.json", [])

    def add_favorites(self, items: list[dict]) -> int:
        """Acrescenta favoritos (sem repetir endereço). Devolve quantos eram novos."""
        current = self.favorites()
        known = {f["url"] for f in current}
        added = 0
        for item in items:
            url = item.get("url", "")
            if url.startswith(("http://", "https://")) and url not in known:
                current.append({"titulo": item.get("titulo") or url, "url": url,
                                "pasta": item.get("pasta") or "Favoritos", "adicionado": time.time()})
                known.add(url)
                added += 1
        if added:
            self._save("favoritos.json", current)
        return added

    def remove_favorite(self, url: str) -> None:
        self._save("favoritos.json", [f for f in self.favorites() if f["url"] != url])

    def search_favorites(self, text: str, limit: int = 6) -> list[dict]:
        from .util import normalize
        q = normalize(text.strip())
        if not q:
            return []
        return [f for f in self.favorites() if q in normalize(f["titulo"]) or q in f["url"].lower()][:limit]

    # Marcações de texto ----------------------------------------------
    def highlights(self) -> dict:
        """{url: {'titulo': ..., 'marcas': [{'texto', 'criado'}]}}"""
        return self._load("marcacoes.json", {})

    def page_highlights(self, url: str) -> list[str]:
        return [m["texto"] for m in self.highlights().get(_page_key(url), {}).get("marcas", [])]

    def add_highlight(self, url: str, title: str, text: str) -> bool:
        text = text.strip()
        if not text or len(text) > 2000:
            return False
        data = self.highlights()
        page = data.setdefault(_page_key(url), {"titulo": title or url, "marcas": []})
        page["titulo"] = title or page.get("titulo") or url
        if any(m["texto"] == text for m in page["marcas"]):
            return False
        page["marcas"].append({"texto": text, "criado": time.time()})
        self._save("marcacoes.json", data)
        return True

    def remove_highlight(self, url: str, text: str | None = None) -> None:
        """Apaga uma marcação, ou todas da página se text for None."""
        data = self.highlights()
        key = _page_key(url)
        if key in data:
            if text is None:
                del data[key]
            else:
                data[key]["marcas"] = [m for m in data[key]["marcas"] if m["texto"] != text]
                if not data[key]["marcas"]:
                    del data[key]
            self._save("marcacoes.json", data)

    # Ler depois -------------------------------------------------------
    def add_read_later(self, url: str, title: str = "") -> bool:
        """Adiciona à fila. Retorna False se o link já estava lá."""
        if any(item["url"] == url for item in self.read_later):
            return False
        self.read_later.append({"url": url, "titulo": title or url, "adicionado": time.time()})
        self._save("ler_depois.json", self.read_later)
        return True

    def remove_read_later(self, url: str) -> None:
        self.read_later = [i for i in self.read_later if i["url"] != url]
        self._save("ler_depois.json", self.read_later)

    # Histórico -----------------------------------------------------------
    HISTORY_MAX = 3000

    def add_history(self, url: str, title: str) -> None:
        if not self.config.get("guardar_historico", True):
            return
        now = time.time()
        if self.history and self.history[-1]["url"] == url:
            self.history[-1].update(titulo=title or self.history[-1]["titulo"], quando=now)
        else:
            self.history.append({"url": url, "titulo": title or url, "quando": now})
            del self.history[:-self.HISTORY_MAX]
        self._save("historico.json", self.history)

    def search_history(self, text: str, limit: int = 8) -> list[dict]:
        from .util import normalize
        q = normalize(text.strip())
        if not q:
            return []
        seen, out = set(), []
        for item in reversed(self.history):
            if item["url"] in seen:
                continue
            if q in normalize(item.get("titulo", "")) or q in item["url"].lower():
                seen.add(item["url"])
                out.append(item)
                if len(out) >= limit:
                    break
        return out

    def complete_host(self, prefix: str) -> str | None:
        """Completa enquanto digita: 'git' -> 'github.com', pelo site mais visitado que começa assim."""
        from .util import host_of
        p = prefix.strip().lower()
        if len(p) < 2 or " " in p or "/" in p:
            return None
        counts: dict[str, int] = {}
        for item in self.history[-1500:]:
            host = host_of(item["url"])
            if host.startswith(p) and host != p:
                counts[host] = counts.get(host, 0) + 1
        return max(counts, key=lambda h: (counts[h], -len(h))) if counts else None

    # Abas e sessão para restaurar ------------------------------------------
    def save_tabs(self, tabs: list[dict], current: int) -> None:
        self.save_state(abas=tabs[:50], aba_atual=current)

    def load_tabs(self) -> tuple[list[dict], int]:
        state = self.load_state()
        tabs = [t for t in state.get("abas", []) if isinstance(t, dict) and t.get("url")]
        return tabs, int(state.get("aba_atual", 0) or 0)

    def save_active_session(self, data: dict | None) -> None:
        self.save_state(sessao_ativa=data)

    def active_session(self) -> dict | None:
        data = self.load_state().get("sessao_ativa")
        return data if isinstance(data, dict) else None

    def clear_history(self) -> None:
        self.history = []
        self._save("historico.json", self.history)

    # Intenções recentes ----------------------------------------------------
    def recent_intentions(self, limit: int = 4) -> list[dict]:
        return self.load_state().get("intencoes", [])[:limit]

    def remember_intention(self, intention: str, minutes: int, only_sites: list[str]) -> None:
        items = [i for i in self.load_state().get("intencoes", [])
                 if i.get("intencao", "").lower() != intention.lower()]
        items.insert(0, {"intencao": intention, "minutos": minutes, "sites": only_sites})
        self.save_state(intencoes=items[:6])

    # Estado interno (última verificação de atualização etc.) ------------
    def load_state(self) -> dict:
        state = self._load("estado.json", {})
        return state if isinstance(state, dict) else {}

    def save_state(self, **values) -> None:
        state = self.load_state()
        state.update(values)
        self._save("estado.json", state)

    # Histórico de sessões --------------------------------------------
    def log_session(self, summary: dict) -> None:
        sessions = self._load("sessoes.json", [])
        sessions.append(summary)
        self._save("sessoes.json", sessions)


def _page_key(url: str) -> str:
    """A mesma página com ou sem #âncora conta como uma só."""
    return url.split("#", 1)[0]
