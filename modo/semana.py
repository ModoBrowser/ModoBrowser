"""Reflect da semana: números dos últimos 7 dias a partir do sessoes.json."""

from datetime import datetime, timedelta

DIAS = ["seg", "ter", "qua", "qui", "sex", "sáb", "dom"]


def week_stats(sessions: list[dict], now: datetime | None = None) -> dict:
    now = now or datetime.now()
    start = (now - timedelta(days=6)).replace(hour=0, minute=0, second=0, microsecond=0)
    days = [(start + timedelta(days=i)).date() for i in range(7)]
    per_day = {d: 0 for d in days}
    answers = {"sim": 0, "em_parte": 0, "nao": 0, None: 0}
    sites: dict[str, int] = {}
    distractions = 0
    ads = 0
    count = 0
    for s in sessions:
        try:
            when = datetime.fromtimestamp(float(s.get("inicio", 0)))
        except (TypeError, ValueError, OverflowError, OSError):
            continue
        if when < start or when > now:
            continue
        count += 1
        per_day[when.date()] = per_day.get(when.date(), 0) + int(s.get("duracao_s", 0))
        answers[s.get("avaliacao") if s.get("avaliacao") in answers else None] += 1
        distractions += int(s.get("distracoes_evitadas", 0))
        ads += int(s.get("anuncios_bloqueados", 0))
        for host, sec in s.get("sites", []):
            sites[host] = sites.get(host, 0) + int(sec)
    top = sorted(sites.items(), key=lambda kv: kv[1], reverse=True)[:5]
    return {
        "dias": [{"rotulo": DIAS[d.weekday()], "data": d.isoformat(), "segundos": per_day[d]} for d in days],
        "total_s": sum(per_day.values()),
        "sessoes": count,
        "respostas": {"sim": answers["sim"], "em_parte": answers["em_parte"], "nao": answers["nao"]},
        "distracoes": distractions,
        "anuncios": ads,
        "sites": [[h, s] for h, s in top],
    }
