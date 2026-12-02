"""Páginas internas: nova aba e tela de atrito (bloqueio gentil)."""

from datetime import datetime
from html import escape
from urllib.parse import quote

from . import PRINCIPIO, TAGLINE
from .logo import SELO, mark_svg
from .styles import PALETTES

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
.cmds { display:grid; grid-template-columns:repeat(2, minmax(0, 1fr)); gap:4px 32px; text-align:left;
        background:var(--card); border:1px solid var(--line); border-radius:14px; padding:14px 22px 10px; margin-top:8px; }
.cmds .wide { grid-column:1 / -1; }
.gtitle { font-size:12px; letter-spacing:.08em; color:var(--accent); margin:6px 0 2px; }
.cmd { display:flex; justify-content:space-between; align-items:center; gap:12px; padding:7px 0;
       border-top:1px solid var(--line); font-size:14px; }
.gtitle + .cmd { border-top:none; }
.cmd .keys { white-space:nowrap; display:flex; gap:4px; align-items:center; }
.cmd .keys kbd { font-size:12px; padding:1px 7px; min-width:24px; text-align:center; }
.cmd .sep { color:var(--muted); margin:0 3px; }
.cmd .hint { color:var(--muted); text-align:right; }
.cmd code { font: 13px ui-monospace, SFMono-Regular, Menlo, monospace; background:var(--line);
            border-radius:6px; padding:1px 7px; color:var(--fg); }
@media (max-width:620px) { .cmds { grid-template-columns:minmax(0, 1fr); } }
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
        ("Próxima aba", [["Ctrl", "Tab"]], [["Meta", "Tab"]]),
        ("Mostrar as abas", [["Ctrl", "B"]], None),
        ("Voltar · avançar", [["Alt", "←"], ["Alt", "→"]], None),
        ("Recarregar", [["Ctrl", "R"]], None),
        ("Tela cheia", [["F11"]], [["Meta", "Ctrl", "F"]]),
    ],
    "Focar": [
        ("Modo foco: entrar e sair", [["Ctrl", "Shift", "F"]], None),
        ("Guardar para ler depois", [["Ctrl", "D"]], None),
        ("Modo leitura", [["Alt", "R"]], None),
        ("Fechar painéis abertos", [["Esc"]], None),
    ],
}

# O que digitar na barra de comandos (Ctrl+K).
DIGITE = [
    (None, "Um endereço ou uma busca: abre na aba atual"),
    ("ir para", "troca de aba pelo nome"),
    ("ler depois", "abre um item da sua fila"),
    ("duplicadas", "fecha abas repetidas"),
    ("configurações", "distrações, limite de abas e tema"),
]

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
    typed = "".join(
        f'<div class="cmd"><span>{escape(does)}</span></div>' if what is None else
        f'<div class="cmd"><span><code>{escape(what)}</code></span><span class="hint">{escape(does)}</span></div>'
        for what, does in DIGITE)
    ctrl = "⌘" if mac else "Ctrl"
    return (f'<div class="label">Comandos úteis</div><div class="cmds">{"".join(groups)}'
            f'<div class="group wide"><div class="gtitle">Na barra de comandos ({ctrl}+K), digite</div>'
            f'{typed}</div></div>')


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


def new_tab_html(intention: str | None, remaining: str | None, read_later: list[dict],
                 now: datetime | None = None, theme: str = "claro", ends_at: float | None = None,
                 mac: bool = False) -> str:
    now = now or datetime.now()
    if intention:
        top = (f'<div class="pill">{escape(intention)} · <span class="restante-frase">faltam '
               f'<span class="restante">{escape(remaining or "")}</span></span></div>')
        action = ""
    else:
        top = ""
        action = f'<a class="btn primary" href="{INTERNAL}/acao/sessao">Entrar no modo foco</a>'

    items = ""
    if read_later:
        links = "".join(
            f'<a href="{INTERNAL}/acao/abrir?url={quote(i["url"], safe="")}">'
            f'{escape(i.get("titulo") or i["url"])}</a>'
            for i in reversed(read_later[-6:])
        )
        items = f'<div class="label">Para ler depois</div><div class="list">{links}</div>'

    return f"""<!doctype html><html lang="pt-BR"><head><meta charset="utf-8">
<title>Nova aba</title><style>{_vars(theme)}{_CSS}</style></head><body><main class="home">
{_mark(theme)}
<div class="brand"><b>MODO</b>{escape(TAGLINE)}</div>
{top}
<h1>{_greeting(now.hour)}.</h1>
<p>{now.strftime('%H:%M')} · Aperte {_keys(["Ctrl", "K"], mac)} para abrir um site ou um comando.</p>
{action}
{items}
{commands_html(mac)}
</main>{_countdown(ends_at, "sessão concluída")}</body></html>"""


def block_html(host: str, target_url: str, intention: str, remaining: str, allow_minutes: int,
               theme: str = "claro", ends_at: float | None = None) -> str:
    q = quote(target_url, safe="")
    return f"""<!doctype html><html lang="pt-BR"><head><meta charset="utf-8">
<title>Uma pausa</title><style>{_vars(theme)}{_CSS}</style></head><body><main>
<div class="eyebrow">Focus</div>
<h1>{escape(host)} ajuda em “{escape(intention)}”?</h1>
<p class="restante-frase">Faltam <span class="restante">{escape(remaining)}</span> da sua sessão.</p>
<a class="btn primary" href="{INTERNAL}/acao/voltar">Voltar ao foco</a><br>
<a class="btn" href="{INTERNAL}/acao/depois?url={q}">Guardar para depois</a><br>
<a class="btn quiet" href="{INTERNAL}/acao/permitir?url={q}">Abrir por {allow_minutes} minutos</a>
<div class="principle">{escape(PRINCIPIO)}</div>
</main>{_countdown(ends_at, "A sessão terminou.")}</body></html>"""
