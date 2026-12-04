"""Sessão de foco: intenção, cronômetro, sites bloqueados e estatísticas."""

import time

from .util import matched_domain


class FocusSession:
    def __init__(self, intention: str, minutes: int, now: float | None = None,
                 only_sites: list[str] | None = None):
        self.intention = intention.strip()
        # Modo "só estes sites": se houver lista, todo o resto ganha a pausa gentil.
        self.only_sites = [s.strip().lower().removeprefix("www.") for s in (only_sites or []) if s.strip()]
        self.ads_blocked = 0
        self.warned = False  # aviso de 2 minutos antes do fim já mostrado
        self.duration = minutes * 60
        self.started = now if now is not None else time.time()
        self.time_by_host: dict[str, float] = {}
        self.blocked: dict[str, int] = {}
        self.held_notifications: list[tuple[str, str]] = []
        self.allowed_until: dict[str, float] = {}

    # Tempo ------------------------------------------------------------
    def remaining(self, now: float | None = None) -> float:
        now = now if now is not None else time.time()
        return max(0.0, self.started + self.duration - now)

    def is_over(self, now: float | None = None) -> bool:
        return self.remaining(now) <= 0

    def tick(self, host: str, seconds: float = 1.0) -> None:
        """Soma tempo ao site que está aberto agora."""
        if host:
            self.time_by_host[host] = self.time_by_host.get(host, 0.0) + seconds

    # Bloqueio ---------------------------------------------------------
    def should_block(self, host: str, distractions: list[str], now: float | None = None) -> bool:
        if not host:
            return False
        if self.only_sites:
            if matched_domain(host, self.only_sites):
                return False
            domain = host.lower().removeprefix("www.")
        else:
            domain = matched_domain(host, distractions)
        if not domain:
            return False
        now = now if now is not None else time.time()
        return self.allowed_until.get(domain, 0) <= now

    def allow_for(self, host: str, distractions: list[str], minutes: int = 5,
                  now: float | None = None) -> None:
        """Libera o site (e seus subdomínios) por alguns minutos."""
        domain = (None if self.only_sites else matched_domain(host, distractions)) or host.lower().removeprefix("www.")
        now = now if now is not None else time.time()
        self.allowed_until[domain] = now + minutes * 60

    def record_block(self, host: str) -> None:
        self.blocked[host] = self.blocked.get(host, 0) + 1

    def hold_notification(self, title: str, message: str) -> None:
        self.held_notifications.append((title, message))

    # Resumo -----------------------------------------------------------
    def summary(self, now: float | None = None) -> dict:
        now = now if now is not None else time.time()
        elapsed = min(now - self.started, self.duration)
        top = sorted(self.time_by_host.items(), key=lambda kv: kv[1], reverse=True)[:5]
        return {
            "intencao": self.intention,
            "inicio": self.started,
            "planejado_min": self.duration // 60,
            "duracao_s": round(max(0.0, elapsed)),
            "completa": self.is_over(now),
            "sites": [[h, round(s)] for h, s in top],
            "distracoes_evitadas": sum(self.blocked.values()),
            "bloqueios": dict(self.blocked),
            "notificacoes": [list(n) for n in self.held_notifications],
            "so_estes_sites": list(self.only_sites),
            "anuncios_bloqueados": self.ads_blocked,
        }
