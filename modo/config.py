"""Configurações e dados salvos em ~/.modo (ou na pasta de MODO_HOME)."""

import json
import os
import time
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
