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
