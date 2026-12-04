"""Páginas internas: nova aba, pausa gentil, respiração, semana, boas-vindas e novidades."""

from datetime import datetime
from html import escape
from urllib.parse import quote

from . import PRINCIPIO, TAGLINE
from .logo import SELO, mark_svg
from .styles import PALETTES
from .util import host_of

INTERNAL = "https://modo.local"

def _vars(theme: str) -> str:
    """Variáveis de cor da página, iguais às da interface do app."""
    p = PALETTES.get(theme, PALETTES["claro"])
    scheme = "dark" if theme == "escuro" else "light"
    return (f":root {{ color-scheme:{scheme}; --bg:{p['bg']}; --fg:{p['fg']}; --muted:{p['muted']}; "
            f"--line:{p['line']}; --card:{p['surface']}; --accent:{p['accent']}; }}")


_CSS = """
* { box-sizing: border-box; }
body { margin:0; min-height:100vh; background:var(--bg); color:var(--fg);
       font: 16px/1.6 'Jost', system-ui, -apple-system, "Segoe UI", Roboto, sans-serif;
       display:flex; align-items:center; justify-content:center; }
main { width:min(560px, 90vw); text-align:center; padding:48px 0; }
h1 { font: 400 32px/1.3 Georgia, "Times New Roman", serif; margin:0 0 8px; }
p { color:var(--muted); margin:0 0 24px; }
a { color:inherit; }
.btn { display:inline-block; padding:10px 20px; border-radius:10px; text-decoration:none;
       border:1px solid var(--line); margin:4px; min-width:220px; }
.btn.primary { background:var(--fg); color:var(--bg); border-color:var(--fg); }
.btn.quiet { border:none; color:var(--muted); font-size:14px; }
.list { text-align:left; background:var(--card); border:1px solid var(--line);
        border-radius:14px; padding:6px 0; margin-top:8px; }
.list a { display:block; padding:8px 18px; text-decoration:none; white-space:nowrap;
          overflow:hidden; text-overflow:ellipsis; }
.list a:hover { background:var(--line); }
.label { font-size:13px; color:var(--muted); text-align:left; margin:32px 0 0 4px; }
kbd { border:1px solid var(--line); border-radius:6px; padding:1px 6px; font-size:13px; }
.mark { display:block; margin:0 auto 14px; width:64px; height:64px; }
.brand { font-size:12px; letter-spacing:.3em; color:var(--muted); margin-bottom:56px; }
.brand b { display:block; color:var(--fg); font-weight:400; font-size:22px; letter-spacing:.42em; padding-left:.42em; margin-bottom:6px; }
@keyframes surge { from { opacity:0; transform:translateY(6px); } to { opacity:1; transform:none; } }
main { animation: surge .6s ease-out both; }
.eyebrow { font-size:12px; letter-spacing:.2em; text-transform:uppercase; color:var(--accent); margin-bottom:14px; }
.principle { font-size:13px; color:var(--muted); margin-top:48px; }
main.home { width:min(720px, 92vw); }
.cmds { column-count:2; column-gap:32px; text-align:left;
        background:var(--card); border:1px solid var(--line); border-radius:14px; padding:14px 22px 10px; margin-top:8px; }
.gtitle { font-size:12px; letter-spacing:.08em; color:var(--accent); margin:6px 0 2px; }
.cmd { display:flex; justify-content:space-between; align-items:center; gap:12px; padding:7px 0;
       border-top:1px solid var(--line); font-size:14px; }
.gtitle + .cmd { border-top:none; }
.cmd .keys { white-space:nowrap; display:flex; gap:4px; align-items:center; }
.cmd .keys kbd { font-size:12px; padding:1px 7px; min-width:24px; text-align:center; }
.cmd .sep { color:var(--muted); margin:0 3px; }
.cmds .group { break-inside:avoid; padding-bottom:6px; }
@media (max-width:620px) { .cmds { column-count:1; } }
.recent { display:flex; flex-wrap:wrap; gap:8px; justify-content:center; margin:4px 0 6px; }
.recent a { border:1px solid var(--line); border-radius:999px; padding:6px 14px; font-size:14px; text-decoration:none; }
.recent a:hover { border-color:var(--fg); }
.recent small { color:var(--muted); margin-left:6px; }
.links { margin-top:14px; font-size:14px; color:var(--muted); }
.links a { color:var(--muted); margin:0 8px; }
.btn.wait { opacity:.45; pointer-events:none; }
.pill { display:inline-block; border:1px solid var(--line); border-radius:999px;
        padding:4px 14px; font-size:14px; color:var(--muted); margin-bottom:28px; }
"""


def _countdown(ends_at: float | None, done_text: str) -> str:
    """Script que atualiza a cada segundo os elementos .restante até o fim da sessão.

    ends_at é o horário de término (segundos desde 1970). Sem ele, o texto fica como veio.
    """
    if not ends_at:
        return ""
    return f"""<script>
(() => {{
  const end = {ends_at * 1000:.0f}, els = document.querySelectorAll('.restante');
  const fmt = s => {{
    const h = Math.floor(s / 3600), m = Math.floor(s % 3600 / 60), r = s % 60, p = n => String(n).padStart(2, '0');
    return h ? h + ':' + p(m) + ':' + p(r) : p(m) + ':' + p(r);
  }};
  const tick = () => {{
    const left = Math.max(0, Math.round((end - Date.now()) / 1000));
    els.forEach(e => {{ e.textContent = fmt(left); }});
    if (left === 0) {{
      clearInterval(t);
      document.querySelectorAll('.restante-frase').forEach(e => {{ e.textContent = {done_text!r}; }});
    }}
  }};
  const t = setInterval(tick, 1000);
  tick();
}})();
</script>"""


# Atalhos e comandos úteis mostrados na página inicial.
# Cada atalho é uma lista de combinações; cada combinação, uma lista de teclas.
# A segunda lista de cada item, se houver, é a do Mac quando difere.
ATALHOS = {
    "Navegar": [
        ("Barra de comandos", [["Ctrl", "K"]], None),
        ("Ir para um endereço", [["Ctrl", "L"]], None),
        ("Nova aba · fechar", [["Ctrl", "T"], ["Ctrl", "W"]], None),
        ("Aba anterior (por uso)", [["Ctrl", "Tab"]], [["Meta", "Tab"]]),
        ("Próxima · anterior na ordem", [["Ctrl", "PgDn"], ["Ctrl", "PgUp"]], None),
        ("Mostrar as abas", [["Ctrl", "B"]], None),
        ("Voltar · avançar", [["Alt", "←"], ["Alt", "→"]], None),
        ("Recarregar", [["Ctrl", "R"]], None),
        ("Reabrir aba fechada", [["Ctrl", "Shift", "T"]], None),
        ("Tela cheia", [["F11"]], [["Meta", "Ctrl", "F"]]),
        ("Janela privada", [["Ctrl", "Shift", "N"]], None),
    ],
    "Página": [
        ("Buscar na página", [["Ctrl", "F"]], None),
        ("Zoom", [["Ctrl", "+"], ["Ctrl", "−"]], None),
        ("Tamanho normal", [["Ctrl", "0"]], None),
        ("Salvar em PDF", [["Ctrl", "P"]], None),
        ("Dividir a tela", [["Ctrl", "Shift", "D"]], None),
        ("Janela flutuante", [["Ctrl", "Shift", "P"]], None),
        ("Resumir a página", [["Alt", "S"]], None),
        ("Preencher senha", [["Ctrl", "Shift", "L"]], None),
        ("Marcar o texto selecionado", [["Ctrl", "Shift", "H"]], None),
        ("Plugins e extensões", [["Ctrl", "Shift", "E"]], None),
    ],
    "Focar": [
        ("Modo foco: entrar e sair", [["Ctrl", "Shift", "F"]], None),
        ("Guardar para ler depois", [["Ctrl", "D"]], None),
        ("Modo leitura", [["Alt", "R"]], None),
        ("Guardar as abas como grupo", [["Ctrl", "Shift", "G"]], None),
        ("Sua semana", [["Ctrl", "Shift", "S"]], None),
        ("Fechar painéis abertos", [["Esc"]], None),
    ],
}

_MAC_KEYS = {"Ctrl": "⌘", "Alt": "⌥", "Shift": "⇧", "Meta": "⌃", "Tab": "⇥"}


def _keys(combo: list[str], mac: bool) -> str:
    return "".join(f"<kbd>{escape(_MAC_KEYS.get(k, k) if mac else k)}</kbd>" for k in combo)


def commands_html(mac: bool = False) -> str:
    """Lista de atalhos e comandos úteis da página inicial."""
    groups = []
    for title, rows in ATALHOS.items():
        items = []
        for label, combos, mac_combos in rows:
            use = mac_combos if (mac and mac_combos) else combos
            keys = '<span class="sep">·</span>'.join(_keys(c, mac) for c in use)
            items.append(f'<div class="cmd"><span>{escape(label)}</span><span class="keys">{keys}</span></div>')
        groups.append(f'<div class="group"><div class="gtitle">{escape(title)}</div>{"".join(items)}</div>')
    return f'<div class="label">Comandos úteis</div><div class="cmds">{"".join(groups)}</div>'


def _mark(theme: str) -> str:
    ink = PALETTES.get(theme, PALETTES["claro"])["fg"]
    return mark_svg(ink, SELO).replace("<svg ", '<svg class="mark" role="img" aria-label="MODO" ', 1)


def _greeting(hour: int) -> str:
    if hour < 5:
        return "Boa noite"
    if hour < 12:
        return "Bom dia"
    if hour < 18:
        return "Boa tarde"
    return "Boa noite"


def _recent_html(recents: list[dict]) -> str:
    if not recents:
        return ""
    chips = "".join(
        f'<a href="{INTERNAL}/acao/retomar?i={i}">{escape(r.get("intencao", ""))}'
        f'<small>{int(r.get("minutos", 25))} min{" · só " + str(len(r.get("sites") or [])) + " sites" if r.get("sites") else ""}</small></a>'
        for i, r in enumerate(recents))
    return f'<div class="label" style="text-align:center;margin-top:18px">Retomar uma intenção</div><div class="recent">{chips}</div>'


def _groups_html(groups: list[dict]) -> str:
    if not groups:
        return ""
    rows = "".join(
        f'<div class="grow"><a href="{INTERNAL}/acao/grupo?op=abrir&nome={quote(g["nome"], safe="")}">'
        f'{escape(g["nome"])}<small>{len(g.get("abas", []))} aba(s)</small></a>'
        f'<a class="x" title="Apagar o grupo" href="{INTERNAL}/acao/grupo?op=apagar&nome={quote(g["nome"], safe="")}">×</a></div>'
        for g in groups[:8])
    return f"""<style>
.groups .grow {{ display:flex; align-items:center; }}
.groups .grow a:first-child {{ flex:1; display:flex; justify-content:space-between; gap:12px; }}
.groups small {{ color:var(--muted); }}
.groups a.x {{ padding:8px 14px; color:var(--muted); }}
</style><div class="label">Grupos de abas</div><div class="list groups">{rows}</div>"""


def new_tab_html(intention: str | None, remaining: str | None, read_later: list[dict],
                 now: datetime | None = None, theme: str = "claro", ends_at: float | None = None,
                 mac: bool = False, recents: list[dict] | None = None, groups: list[dict] | None = None,
                 profile: str = "") -> str:
    now = now or datetime.now()
    if intention:
        top = (f'<div class="pill">{escape(intention)} · <span class="restante-frase">faltam '
               f'<span class="restante">{escape(remaining or "")}</span></span></div>')
        action = ""
    else:
        top = ""
        action = (f'<a class="btn primary" href="{INTERNAL}/acao/sessao">Entrar no modo foco</a>'
                  + _recent_html(recents or []))

    items = ""
    if read_later:
        links = "".join(
            f'<a href="{INTERNAL}/acao/abrir?url={quote(i["url"], safe="")}">'
            f'{escape(i.get("titulo") or i["url"])}</a>'
            for i in reversed(read_later[-6:])
        )
        items = f'<div class="label">Para ler depois</div><div class="list">{links}</div>'
    items += _groups_html(groups or [])
    profile_pill = f'<div class="pill">{escape(profile)}</div>' if profile and not intention else ""

    return f"""<!doctype html><html lang="pt-BR"><head><meta charset="utf-8">
<title>Nova aba</title><style>{_vars(theme)}{_CSS}</style></head><body><main class="home">
{_mark(theme)}
<div class="brand"><b>MODO</b>{escape(TAGLINE)}</div>
{top}{profile_pill}
<h1>{_greeting(now.hour)}.</h1>
<p>{now.strftime('%H:%M')} · Aperte {_keys(["Ctrl", "K"], mac)} para abrir um site ou um comando.</p>
{action}
{items}
{commands_html(mac)}
<div class="links"><a href="{INTERNAL}/acao/semana">Sua semana</a>·<a href="{INTERNAL}/acao/favoritos">Favoritos</a>·<a href="{INTERNAL}/acao/marcacoes">Marcações</a>·<a href="{INTERNAL}/acao/downloads">Downloads</a>·<a href="{INTERNAL}/acao/sugestao">Enviar sugestão</a></div>
</main>{_countdown(ends_at, "sessão concluída")}</body></html>"""


_WAIT_JS = """<script>
(() => {
  const b = document.getElementById('liberar'); if (!b) return;
  const label = b.dataset.label; let n = 5;
  const tick = () => { if (n <= 0) { b.classList.remove('wait'); b.textContent = label; clearInterval(t); return; }
    b.textContent = 'Respire… ' + n; n -= 1; };
  const t = setInterval(tick, 1000); tick();
})();
</script>"""


def block_html(host: str, target_url: str, intention: str, remaining: str, allow_minutes: int,
               theme: str = "claro", ends_at: float | None = None, only_sites: bool = False) -> str:
    q = quote(target_url, safe="")
    question = (f"{escape(host)} não está na sua lista desta sessão." if only_sites
                else f"{escape(host)} ajuda em “{escape(intention)}”?")
    return f"""<!doctype html><html lang="pt-BR"><head><meta charset="utf-8">
<title>Uma pausa</title><style>{_vars(theme)}{_CSS}</style></head><body><main>
<div class="eyebrow">Focus</div>
<h1>{question}</h1>
<p class="restante-frase">Faltam <span class="restante">{escape(remaining)}</span> da sua sessão.</p>
<a class="btn primary" href="{INTERNAL}/acao/voltar">Voltar ao foco</a><br>
<a class="btn" href="{INTERNAL}/acao/depois?url={q}">Guardar para depois</a><br>
<a class="btn quiet wait" id="liberar" data-label="Abrir por {allow_minutes} minutos" href="{INTERNAL}/acao/permitir?url={q}">Abrir por {allow_minutes} minutos</a>
<div class="principle">{escape(PRINCIPIO)}</div>
</main>{_countdown(ends_at, "A sessão terminou.")}{_WAIT_JS}</body></html>"""


def breathe_html(theme: str = "claro", ends_at: float | None = None, minutes: int = 5) -> str:
    """Pausa entre sessões: o ensō cresce e encolhe no ritmo da respiração (4 s e 4 s)."""
    p = PALETTES.get(theme, PALETTES["claro"])
    return f"""<!doctype html><html lang="pt-BR"><head><meta charset="utf-8">
<title>Pausa</title><style>{_vars(theme)}{_CSS}
.ring {{ width:260px; height:260px; margin:10px auto 26px; animation: respira 8s ease-in-out infinite; }}
@keyframes respira {{ 0%, 100% {{ transform: scale(.72); }} 50% {{ transform: scale(1); }} }}
.fase::before {{ content:"Inspire"; animation: fase 8s steps(1) infinite; }}
@keyframes fase {{ 0% {{ content:"Inspire"; }} 50% {{ content:"Expire"; }} }}
.fase {{ font-size:22px; color:var(--fg); display:block; margin-bottom:6px; }}
@media (prefers-reduced-motion: reduce) {{ .ring {{ animation:none; }} .fase::before {{ content:"Respire devagar"; animation:none; }} }}
</style></head><body><main>
<div class="eyebrow">Pausa</div>
<svg class="ring" viewBox="0 0 100 100" aria-hidden="true">
  <path d="M82.17 23 A42 42 0 1 1 57.29 8.64" fill="none" stroke="{p['fg']}" stroke-width="2.4" stroke-linecap="round"/>
  <circle cx="72.5" cy="14.5" r="2.6" fill="{SELO}"/>
</svg>
<span class="fase" aria-live="polite"></span>
<p class="restante-frase">Faltam <span class="restante">{minutes:02d}:00</span> de pausa.</p>
<a class="btn primary" href="{INTERNAL}/acao/sessao">Entrar de novo</a><br>
<a class="btn quiet" href="{INTERNAL}/acao/fim-pausa">Terminar a pausa</a>
<div class="principle">Levante, beba água, olhe para longe.</div>
</main>{_countdown(ends_at, "Pausa concluída.")}</body></html>"""


def _fmt_h(seconds: int) -> str:
    m = seconds // 60
    return f"{m // 60} h {m % 60:02d}" if m >= 60 else f"{m} min"


def week_html(stats: dict, theme: str = "claro") -> str:
    days = stats["dias"]
    top = max((d["segundos"] for d in days), default=0) or 1
    bars = "".join(
        f'<div class="day"><div class="bar"><i style="height:{max(2, round(d["segundos"] / top * 100))}%"></i></div>'
        f'<b>{_fmt_h(d["segundos"]) if d["segundos"] else "–"}</b><span>{escape(d["rotulo"])}</span></div>'
        for d in days)
    r = stats["respostas"]
    sites = "".join(f'<div class="cmd"><span>{escape(h)}</span><span class="keys">{_fmt_h(sec)}</span></div>'
                    for h, sec in stats["sites"]) or '<div class="cmd"><span>Nenhum site registrado.</span></div>'
    empty = "" if stats["sessoes"] else "<p>Nenhuma sessão nos últimos 7 dias. A primeira começa com uma intenção.</p>"
    return f"""<!doctype html><html lang="pt-BR"><head><meta charset="utf-8">
<title>Sua semana</title><style>{_vars(theme)}{_CSS}
.week {{ display:grid; grid-template-columns:repeat(7, minmax(0, 1fr)); gap:10px; margin:18px 0 8px; }}
.day {{ display:flex; flex-direction:column; align-items:center; gap:4px; font-size:12px; color:var(--muted); }}
.day b {{ font-weight:400; color:var(--fg); font-size:12px; white-space:nowrap; }}
.bar {{ height:120px; width:100%; max-width:36px; display:flex; align-items:flex-end; background:var(--line); border-radius:8px; overflow:hidden; }}
.bar i {{ display:block; width:100%; background:var(--accent); border-radius:8px; }}
.nums {{ display:grid; grid-template-columns:repeat(3, minmax(0, 1fr)); gap:10px; margin:18px 0; }}
.nums div {{ background:var(--card); border:1px solid var(--line); border-radius:12px; padding:12px; }}
.nums b {{ display:block; font-size:26px; font-weight:400; color:var(--fg); }}
.nums span {{ font-size:13px; color:var(--muted); }}
</style></head><body><main class="home">
<div class="eyebrow">Reflect · últimos 7 dias</div>
<h1>{_fmt_h(stats["total_s"])} de foco em {stats["sessoes"]} {"sessão" if stats["sessoes"] == 1 else "sessões"}.</h1>
{empty}
<div class="week">{bars}</div>
<div class="nums">
  <div><b>{r["sim"]}</b><span>fiz o que pretendia</span></div>
  <div><b>{r["em_parte"]}</b><span>fiz em parte</span></div>
  <div><b>{r["nao"]}</b><span>não fiz</span></div>
  <div><b>{stats["distracoes"]}</b><span>distrações evitadas</span></div>
  <div><b>{stats["anuncios"]}</b><span>anúncios bloqueados em sessão</span></div>
  <div><b>{len(stats["sites"])}</b><span>sites principais</span></div>
</div>
<div class="label">Onde o tempo foi</div>
<div class="cmds" style="column-count:1"><div>{sites}</div></div>
<a class="btn primary" style="margin-top:26px" href="{INTERNAL}/acao/sessao">Entrar no modo foco</a>
<div class="principle">{escape(PRINCIPIO)}</div>
</main></body></html>"""


def welcome_html(theme: str = "claro", can_import: str = "") -> str:
    """Apresentação da primeira abertura: Entrar, Focar, Refletir e um último passo para começar.

    can_import: nome do navegador de onde dá para trazer favoritos ("Chrome"), ou "" se nenhum.
    """
    a = f"{INTERNAL}/acao"
    import_btn = (f'<a class="btn" href="{a}/importar">Trazer favoritos e senhas do {escape(can_import)}</a><br>'
                  if can_import else "")
    return f"""<!doctype html><html lang="pt-BR"><head><meta charset="utf-8">
<title>Bem-vindo ao MODO</title><style>{_vars(theme)}{_CSS}
main.tour {{ width:min(620px, 92vw); }}
.step {{ display:none; }}
.step.on {{ display:block; animation:in .35s ease both; }}
@keyframes in {{ from {{ opacity:0; transform:translateY(8px); }} to {{ opacity:1; transform:none; }} }}
@media (prefers-reduced-motion: reduce) {{ .step.on {{ animation:none; }} }}
.num {{ font-size:12px; letter-spacing:.16em; text-transform:uppercase; color:var(--accent); margin:18px 0 4px; }}
.step h1 {{ margin-top:4px; }}
.step p {{ max-width:470px; margin:0 auto 6px; }}
.mock {{ background:var(--card); border:1px solid var(--line); border-radius:16px; padding:22px; margin:26px auto 22px;
         max-width:440px; text-align:left; box-shadow:0 12px 34px rgba(0,0,0,.06); }}
.mock .q {{ font:400 19px/1.35 Georgia, serif; margin-bottom:12px; }}
.mock .field {{ border:1px solid var(--line); border-radius:10px; padding:10px 12px; font-size:15px; }}
.mock .field i {{ display:inline-block; width:1px; height:17px; background:var(--fg); vertical-align:-3px;
                  margin-left:2px; animation:blink 1s steps(1) infinite; }}
@keyframes blink {{ 50% {{ opacity:0; }} }}
.chips {{ display:flex; gap:8px; margin-top:12px; }}
.chips span {{ border:1px solid var(--line); border-radius:99px; padding:4px 14px; font-size:14px; color:var(--muted); }}
.chips span.sel {{ background:var(--fg); color:var(--bg); border-color:var(--fg); }}
.mock .host {{ font-size:13px; color:var(--muted); }}
.mock .row {{ display:flex; justify-content:space-between; align-items:center; gap:12px; margin-top:14px; }}
.mock .tiny {{ font-size:13px; padding:6px 14px; border-radius:9px; background:var(--fg); color:var(--bg); }}
.mock .tiny.q2 {{ background:none; color:var(--muted); padding:6px 4px; }}
.stat {{ display:flex; gap:22px; margin-bottom:14px; }}
.stat b {{ display:block; font:400 26px/1.1 Georgia, serif; }}
.stat span {{ font-size:13px; color:var(--muted); }}
.keys {{ font-size:28px; margin:26px 0 8px; }}
.keys kbd {{ font-size:22px; padding:6px 14px; }}
.dots {{ display:flex; justify-content:center; gap:8px; margin:22px 0 8px; }}
.dots button {{ width:8px; height:8px; border-radius:99px; border:0; padding:0; background:var(--line); cursor:pointer; }}
.dots button.on {{ background:var(--fg); width:22px; }}
.nav {{ display:flex; justify-content:center; gap:10px; align-items:center; }}
.nav button {{ font:inherit; font-size:15px; padding:10px 22px; border-radius:10px; cursor:pointer;
               border:1px solid var(--line); background:none; color:var(--fg); }}
.nav button.primary {{ background:var(--fg); color:var(--bg); border-color:var(--fg); }}
.nav button[hidden] {{ display:none; }}
.skip {{ display:inline-block; margin-top:8px; font-size:13px; color:var(--muted); text-decoration:none; }}
.skip[hidden] {{ display:none; }}
</style></head><body><main class="home tour">
{_mark(theme)}
<div class="brand"><b>MODO</b>{escape(TAGLINE)}</div>

<section class="step on" data-step="1">
  <div class="num">1 de 3 · Entrar</div>
  <h1>Comece dizendo o que você quer fazer.</h1>
  <p>Cada sessão começa com uma intenção e um tempo. Escrever a intenção já separa o que importa do resto.</p>
  <div class="mock" aria-hidden="true">
    <div class="q">No que você quer focar agora?</div>
    <div class="field">Escrever o relatório de vendas<i></i></div>
    <div class="chips"><span>25 min</span><span class="sel">50 min</span><span>90 min</span></div>
  </div>
</section>

<section class="step" data-step="2">
  <div class="num">2 de 3 · Focar</div>
  <h1>O resto do mundo espera um pouco.</h1>
  <p>A interface some. Quando um site que distrai aparece, o MODO faz uma pausa gentil e lembra da sua intenção. Você sempre pode seguir em frente.</p>
  <div class="mock" aria-hidden="true">
    <div class="host">instagram.com</div>
    <div class="q" style="margin:6px 0 4px">Isso pode esperar?</div>
    <div class="host">Agora você está em: Escrever o relatório de vendas</div>
    <div class="row"><span class="tiny">Voltar ao foco</span><span class="tiny q2">Liberar 5 minutos</span></div>
  </div>
</section>

<section class="step" data-step="3">
  <div class="num">3 de 3 · Refletir</div>
  <h1>No fim, um olhar honesto. Sem culpa.</h1>
  <p>Ao terminar, o MODO mostra onde o tempo foi e pergunta como foi. Com o tempo, você vê seus padrões em “Sua semana”.</p>
  <div class="mock" aria-hidden="true">
    <div class="stat"><div><b>48 min</b><span>focado</span></div><div><b>2</b><span>pausas gentis</span></div></div>
    <div class="q" style="font-size:17px">Conseguiu o que queria?</div>
    <div class="chips"><span class="sel">Sim</span><span>Em parte</span><span>Não</span></div>
  </div>
</section>

<section class="step" data-step="4">
  <div class="num">Pronto</div>
  <h1>Tudo começa com uma tecla.</h1>
  <div class="keys"><kbd>Ctrl</kbd> <kbd>K</kbd></div>
  <p>Abre sites, buscas e todos os comandos: entrar no foco, abas, resumo da página, grupos e mais.</p>
  <div style="margin-top:26px">
    {import_btn}<a class="btn primary" href="{a}/sessao">Entrar no modo foco</a><br>
    <a class="btn quiet" href="{a}/inicio">Só navegar por enquanto</a>
  </div>
</section>

<div class="dots" role="tablist" aria-label="Passos"></div>
<div class="nav"><button id="back" hidden>Voltar</button><button id="next" class="primary">Próximo</button></div>
<a class="skip" id="skip" href="{a}/inicio">Pular a apresentação</a>
<div class="principle">{escape(PRINCIPIO)}</div>
</main>
<script>
(() => {{
  const steps = [...document.querySelectorAll('.step')];
  const dots = document.querySelector('.dots');
  const back = document.getElementById('back'), next = document.getElementById('next');
  const skip = document.getElementById('skip');
  let at = 0;
  steps.forEach((_, i) => {{
    const b = document.createElement('button');
    b.setAttribute('aria-label', 'Passo ' + (i + 1));
    b.onclick = () => go(i);
    dots.appendChild(b);
  }});
  function go(i) {{
    at = Math.max(0, Math.min(steps.length - 1, i));
    steps.forEach((s, j) => s.classList.toggle('on', j === at));
    [...dots.children].forEach((d, j) => d.classList.toggle('on', j === at));
    back.hidden = at === 0;
    const last = at === steps.length - 1;
    next.hidden = last; skip.hidden = last;
    document.body.dataset.passo = at + 1;
  }}
  back.onclick = () => go(at - 1);
  next.onclick = () => go(at + 1);
  document.addEventListener('keydown', e => {{
    if (e.key === 'ArrowRight') go(at + 1);
    if (e.key === 'ArrowLeft') go(at - 1);
  }});
  go(0);
}})();
</script></body></html>"""


def news_html(version: str, notes: list[tuple[str, str]], theme: str = "claro") -> str:
    items = "".join(f'<div class="cmd" style="display:block"><b style="font-weight:500">{escape(t)}</b>'
                    f'<div style="color:var(--muted)">{escape(d)}</div></div>' for t, d in notes)
    return f"""<!doctype html><html lang="pt-BR"><head><meta charset="utf-8">
<title>Novidades do MODO</title><style>{_vars(theme)}{_CSS}</style></head><body><main class="home">
{_mark(theme)}
<div class="eyebrow">Atualizado</div>
<h1>O que há de novo no MODO {escape(version)}</h1>
<div class="cmds" style="column-count:1"><div>{items}</div></div>
<a class="btn primary" style="margin-top:26px" href="{INTERNAL}/acao/inicio">Continuar</a>
</main></body></html>"""


def _plugin_card(title: str, meta: str, desc: str, actions: list[tuple[str, str, str]], off: bool = False) -> str:
    buttons = "".join(f'<a class="mini {cls}" href="{escape(href)}">{escape(label)}</a>' for label, href, cls in actions)
    return (f'<div class="card{" off" if off else ""}"><div class="head"><b>{escape(title)}</b>'
            f'<span>{escape(meta)}</span></div><p>{escape(desc)}</p><div class="acts">{buttons}</div></div>')


def plugins_html(theme: str, extensions: list[dict], plugins: list[dict], examples: list[dict],
                 ext_supported: bool) -> str:
    """Tela 'Plugins e extensões'. Cada ação é um link https://modo.local/acao/..."""
    a = f"{INTERNAL}/acao"
    if not ext_supported:
        ext_block = "<p>As extensões do Chrome precisam de uma versão mais nova do motor (Qt 6.10 ou mais). Atualize o MODO.</p>"
    else:
        cards = "".join(_plugin_card(
            e["nome"], (f'v{e["versao"]} · ' if e["versao"] else "") + ("ativa" if e["ativa"] else "desativada"),
            e["descricao"] or e["erro"] or "",
            ([("Abrir", f'{a}/extensao?op=abrir&id={e["id"]}', "")] if e["ativa"] and e["popup"] else [])
            + [("Desativar" if e["ativa"] else "Ativar", f'{a}/extensao?op={"desativar" if e["ativa"] else "ativar"}&id={e["id"]}', ""),
               ("Remover", f'{a}/extensao?op=remover&id={e["id"]}', "quiet")],
            off=not e["ativa"]) for e in extensions) or "<p>Nenhuma extensão instalada.</p>"
        ext_block = f"""{cards}
<form class="install" action="{a}/instalar-loja" method="get">
  <label for="loja">Link da extensão na Chrome Web Store</label>
  <div class="row"><input id="loja" name="url" placeholder="https://chromewebstore.google.com/detail/…" autocomplete="off">
  <button type="submit">Instalar</button></div>
</form>
<p class="small">Ou instale de um arquivo: <a href="{a}/instalar-extensao?tipo=arquivo">.zip ou .crx</a> · <a href="{a}/instalar-extensao?tipo=pasta">pasta descompactada</a>.
Só extensões Manifest V3 funcionam, e algumas podem funcionar só em parte no motor do MODO.</p>"""

    installed = "".join(_plugin_card(
        p["nome"], ("ativo" if p["ativo"] else "desativado") + (f' · {p["onde"]}' if p["onde"] else ""), p["descricao"],
        [("Desativar" if p["ativo"] else "Ativar", f'{a}/plugin?op={"desativar" if p["ativo"] else "ativar"}&id={p["id"]}', ""),
         ("Remover", f'{a}/plugin?op=remover&id={p["id"]}', "quiet")], off=not p["ativo"]) for p in plugins
    ) or "<p>Nenhum plugin instalado ainda.</p>"
    sample = "".join(_plugin_card(e["nome"], e["onde"], e["descricao"],
                                  [("Instalar", f'{a}/exemplo?id={e["id"]}', "")]) for e in examples)
    sample_block = f'<div class="label">Exemplos para instalar</div>{sample}' if sample else ""

    return f"""<!doctype html><html lang="pt-BR"><head><meta charset="utf-8">
<title>Plugins e extensões</title><style>{_vars(theme)}{_CSS}
body {{ align-items:flex-start; }}
main.home {{ text-align:left; }}
h2 {{ font: 400 22px/1.3 Georgia, serif; margin:34px 0 6px; }}
.card {{ background:var(--card); border:1px solid var(--line); border-radius:14px; padding:14px 16px; margin:10px 0; }}
.card.off {{ opacity:.65; }}
.card .head {{ display:flex; justify-content:space-between; gap:12px; align-items:baseline; }}
.card .head span {{ font-size:13px; color:var(--muted); white-space:nowrap; }}
.card p {{ font-size:14px; margin:6px 0 10px; }}
.acts {{ display:flex; gap:8px; flex-wrap:wrap; }}
.mini {{ font-size:13px; border:1px solid var(--line); border-radius:8px; padding:4px 12px; text-decoration:none; }}
.mini:hover {{ border-color:var(--fg); }}
.mini.quiet {{ border-color:transparent; color:var(--muted); }}
.small {{ font-size:13px; }}
.install {{ margin:16px 0 6px; }}
.install label {{ font-size:13px; color:var(--muted); }}
.row {{ display:flex; gap:8px; margin-top:6px; }}
.row input {{ flex:1; min-width:0; font:inherit; font-size:14px; padding:9px 12px; border-radius:10px;
              border:1px solid var(--line); background:var(--card); color:var(--fg); }}
.row button {{ font:inherit; font-size:14px; padding:9px 16px; border-radius:10px; border:0; background:var(--fg); color:var(--bg); cursor:pointer; }}
</style></head><body><main class="home">
<div class="eyebrow">Plugins e extensões</div>
<h1>Deixe o MODO do seu jeito.</h1>
<p>Plugins e extensões rodam nas páginas que você abre. Instale só o que você confia.</p>
<h2>Plugins do MODO</h2>
<p class="small">Scripts e estilos por site, comandos novos na barra de comandos e reações aos momentos da sessão.
<a href="{a}/pasta-plugins">Abrir a pasta de plugins</a> para criar o seu (veja o README).</p>
{installed}
{sample_block}
<h2>Extensões do Chrome</h2>
{ext_block}
<div class="principle">{escape(PRINCIPIO)}</div>
</main></body></html>"""


def highlights_html(theme: str, pages: dict) -> str:
    """Tela 'Marcações': os trechos marcados, agrupados por página."""
    a = f"{INTERNAL}/acao"
    ordered = sorted(pages.items(), key=lambda kv: max((m.get("criado", 0) for m in kv[1].get("marcas", [])), default=0),
                     reverse=True)
    blocks = []
    for url, page in ordered:
        marks = "".join(
            f'<li><span><mark>{escape(m["texto"])}</mark></span><a class="x" title="Apagar" '
            f'href="{a}/marcacao?op=apagar&url={quote(url, safe="")}&texto={quote(m["texto"], safe="")}">×</a></li>'
            for m in page.get("marcas", []))
        blocks.append(f'<section><a class="page" href="{escape(url)}">{escape(page.get("titulo") or url)}</a>'
                      f'<div class="host">{escape(url)}</div><ul>{marks}</ul></section>')
    body = "".join(blocks) or ("<p>Nenhuma marcação ainda. Selecione um trecho numa página e aperte "
                               "<kbd>Ctrl</kbd><kbd>Shift</kbd><kbd>H</kbd>.</p>")
    return f"""<!doctype html><html lang="pt-BR"><head><meta charset="utf-8">
<title>Marcações</title><style>{_vars(theme)}{_CSS}
body {{ align-items:flex-start; }}
main.home {{ text-align:left; }}
section {{ background:var(--card); border:1px solid var(--line); border-radius:14px; padding:14px 18px; margin:12px 0; }}
a.page {{ font-weight:600; text-decoration:none; }}
.host {{ font-size:12px; color:var(--muted); overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }}
ul {{ list-style:none; padding:0; margin:10px 0 0; }}
li {{ display:flex; gap:10px; align-items:flex-start; padding:6px 0; border-top:1px solid var(--line); }}
li span {{ flex:1; font:16px/1.6 Georgia, serif; }}
li mark {{ color:inherit; background:linear-gradient(transparent 50%, rgba(232,190,80,.4) 0);
          -webkit-box-decoration-break:clone; box-decoration-break:clone; }}
a.x {{ color:var(--muted); text-decoration:none; padding:0 4px; }}
</style></head><body><main class="home">
<div class="eyebrow">Marcações</div>
<h1>O que valeu guardar.</h1>
<p>Trechos que você marcou com <kbd>Ctrl</kbd><kbd>Shift</kbd><kbd>H</kbd>. Eles voltam marcados quando você reabre a página.</p>
{body}
<div class="principle">{escape(PRINCIPIO)}</div>
</main></body></html>"""


def feedback_html(theme: str, version: str, system: str, email: bool, sent: str = "") -> str:
    """Tela 'Enviar sugestão'. O texto só sai do MODO pelo caminho que a pessoa escolher."""
    a = f"{INTERNAL}/acao"
    mail_btn = '<button name="op" value="email">Enviar por e-mail</button>' if email else ""
    note = f'<p class="ok">{escape(sent)}</p>' if sent else ""
    return f"""<!doctype html><html lang="pt-BR"><head><meta charset="utf-8">
<title>Enviar sugestão</title><style>{_vars(theme)}{_CSS}
main.home {{ text-align:left; }}
form {{ margin-top:22px; }}
.kinds {{ display:flex; gap:8px; flex-wrap:wrap; margin-bottom:14px; }}
.kinds label {{ border:1px solid var(--line); border-radius:99px; padding:6px 16px; cursor:pointer; font-size:14px; }}
.kinds input {{ position:absolute; opacity:0; }}
.kinds label:has(input:checked) {{ background:var(--fg); color:var(--bg); border-color:var(--fg); }}
textarea {{ width:100%; min-height:170px; font:inherit; font-size:15px; padding:12px 14px; border-radius:12px;
            border:1px solid var(--line); background:var(--card); color:var(--fg); resize:vertical; }}
.meta {{ font-size:13px; color:var(--muted); margin:8px 0 18px; }}
.acts {{ display:flex; gap:8px; flex-wrap:wrap; }}
.acts button {{ font:inherit; font-size:14px; padding:10px 18px; border-radius:10px; cursor:pointer;
                border:1px solid var(--line); background:none; color:var(--fg); }}
.acts button.primary {{ background:var(--fg); color:var(--bg); border-color:var(--fg); }}
.ok {{ background:var(--card); border:1px solid var(--line); border-radius:10px; padding:10px 14px; }}
</style></head><body><main class="home">
<div class="eyebrow">Enviar sugestão</div>
<h1>Conte o que funcionou e o que atrapalhou.</h1>
<p>Cada mensagem é lida. Problemas, ideias e elogios ajudam a decidir a próxima versão.</p>
{note}
<form action="{a}/sugestao" method="get">
  <div class="kinds" role="radiogroup" aria-label="Tipo">
    <label><input type="radio" name="tipo" value="Problema" checked> Algo atrapalhou</label>
    <label><input type="radio" name="tipo" value="Ideia"> Tenho uma ideia</label>
    <label><input type="radio" name="tipo" value="Elogio"> Algo foi bom</label>
  </div>
  <textarea name="texto" required placeholder="O que aconteceu? O que você estava tentando fazer?"></textarea>
  <div class="meta">Vai junto: MODO {escape(version)} · {escape(system)}. Nenhum site, histórico ou dado seu é enviado.</div>
  <div class="acts">
    <button class="primary" name="op" value="copiar">Copiar texto</button>
    {mail_btn}
    <button name="op" value="github">Abrir no GitHub</button>
  </div>
</form>
<p class="small" style="font-size:13px;color:var(--muted);margin-top:14px">“Copiar texto” serve para colar onde for mais fácil para você: WhatsApp, e-mail, Telegram.</p>
<div class="principle">{escape(PRINCIPIO)}</div>
</main></body></html>"""


def import_html(theme: str, profiles: list[dict], favorites: int, vault_name: str, vault_ok: bool,
                logins: list[dict]) -> str:
    """Tela 'Trazer do Chrome': favoritos direto do navegador, senhas por um .csv exportado."""
    a = f"{INTERNAL}/acao"
    if profiles:
        rows = "".join(
            f'<div class="item"><div><b>{escape(p["navegador"])}</b> · {escape(p["perfil"])}'
            f'<small>{p["total"]} favorito(s)</small></div>'
            f'<a class="mini" href="{a}/importar-favoritos?arquivo={quote(str(p["arquivo"]), safe="")}">Trazer</a></div>'
            for p in profiles)
    else:
        rows = "<p>Não encontrei Chrome, Edge, Brave ou Chromium neste computador.</p>"
    fav_line = (f'<p class="small">Você tem {favorites} favorito(s) no MODO. <a href="{a}/favoritos">Ver favoritos</a> · '
                f'eles também aparecem na barra de comandos (<kbd>Ctrl</kbd> <kbd>K</kbd>).</p>' if favorites else "")
    if vault_ok:
        pw_block = f"""<ol>
<li>No Chrome, abra <b>Gerenciador de senhas → Configurações → Exportar senhas</b> e salve o arquivo .csv.</li>
<li><a href="{a}/importar-senhas">Escolher o arquivo .csv</a></li>
<li>Depois de importar, o MODO oferece apagar o .csv, porque ele guarda as senhas sem proteção.</li></ol>
<p class="small">As senhas ficam no {escape(vault_name)}, não num arquivo do MODO. Para preencher num site, aperte
<kbd>Ctrl</kbd> <kbd>Shift</kbd> <kbd>L</kbd>.</p>"""
    else:
        pw_block = ("<p>Para guardar senhas, o MODO usa o cofre do sistema, e não encontrei um aqui. No Linux, instale o "
                    "pacote <b>libsecret-tools</b> (comando <code>secret-tool</code>) e abra esta tela de novo.</p>")
    saved = "".join(
        f'<div class="item"><div>{escape(l["site"])}<small>{escape(l["usuario"] or "sem usuário")}</small></div>'
        f'<a class="mini quiet" href="{a}/senha?op=remover&id={escape(l["id"])}">Remover</a></div>' for l in logins)
    saved_block = f'<div class="label">Senhas guardadas ({len(logins)})</div><div class="box">{saved}</div>' if logins else ""
    return f"""<!doctype html><html lang="pt-BR"><head><meta charset="utf-8">
<title>Trazer do Chrome</title><style>{_vars(theme)}{_CSS}{_LIST_CSS}</style></head><body><main class="home">
<div class="eyebrow">Trazer do Chrome</div>
<h1>Leve o que importa, deixe o resto.</h1>
<p>Favoritos e senhas do navegador que você usava. Nada é apagado de lá.</p>
<h2>Favoritos</h2>
<div class="box">{rows}</div>
{fav_line}
<h2>Senhas</h2>
{pw_block}
{saved_block}
<div class="principle">{escape(PRINCIPIO)}</div>
</main></body></html>"""


def favorites_html(theme: str, favorites: list[dict]) -> str:
    a = f"{INTERNAL}/acao"
    folders: dict[str, list[dict]] = {}
    for f in favorites:
        folders.setdefault(f.get("pasta") or "Favoritos", []).append(f)
    blocks = "".join(
        f'<div class="label">{escape(folder)}</div><div class="box">' + "".join(
            f'<div class="item"><a href="{escape(f["url"])}">{escape(f["titulo"])}<small>{escape(host_of(f["url"]))}</small></a>'
            f'<a class="mini quiet" title="Remover" href="{a}/favorito?op=remover&url={quote(f["url"], safe="")}">×</a></div>'
            for f in items) + "</div>"
        for folder, items in folders.items())
    body = blocks or (f'<p>Nenhum favorito ainda. <a href="{a}/importar">Trazer do Chrome</a> ou use '
                      '“Adicionar aos favoritos” na barra de comandos.</p>')
    return f"""<!doctype html><html lang="pt-BR"><head><meta charset="utf-8">
<title>Favoritos</title><style>{_vars(theme)}{_CSS}{_LIST_CSS}</style></head><body><main class="home">
<div class="eyebrow">Favoritos</div>
<h1>Seus lugares de sempre.</h1>
<p>Também dá para achar qualquer um deles digitando na barra de comandos (<kbd>Ctrl</kbd> <kbd>K</kbd>).</p>
{body}
<div class="principle">{escape(PRINCIPIO)}</div>
</main></body></html>"""


_LIST_CSS = """
body { align-items:flex-start; }
main.home { text-align:left; }
h2 { font: 400 22px/1.3 Georgia, serif; margin:34px 0 8px; }
.box { background:var(--card); border:1px solid var(--line); border-radius:14px; margin:8px 0 12px; overflow:hidden; }
.item { display:flex; justify-content:space-between; align-items:center; gap:12px; padding:10px 16px;
        border-top:1px solid var(--line); }
.item:first-child { border-top:0; }
.item a:first-child, .item > div { min-width:0; text-decoration:none; }
.item small { display:block; font-size:12px; color:var(--muted); overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }
.mini { font-size:13px; border:1px solid var(--line); border-radius:8px; padding:4px 12px; text-decoration:none; white-space:nowrap; }
.mini.quiet { border-color:transparent; color:var(--muted); }
.small { font-size:13px; }
ol { padding-left:20px; } ol li { margin:6px 0; }
"""
