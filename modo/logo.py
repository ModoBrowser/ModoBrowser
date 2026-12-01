"""Logo do MODO: o monge dentro do ensō — sentar, respirar, uma coisa de cada vez.

Uma única fonte para o desenho, usada pelo app (nova aba, telas Enter e Reflect)
e por scripts/gerar_icones.py, que gera os ícones de cada sistema.
"""

TINTA = "#1A1A18"
PAPEL = "#F1EDE4"
NOITE = "#141413"
SELO = "#B8432F"

_ENSO = "M82.17 23 A42 42 0 1 1 57.29 8.64"
_BODY = "M29 75 C30.5 61 39 53 50 53 C61 53 69.5 61 71 75 Z"
_NECK = "M45.5 53.5 L50 61 L54.5 53.5"
# Abaixo de 24 px o ensō sai e fica só o monge, maior.
_SMALL_HEAD = (50, 38, 13)
_SMALL_BODY = "M22 80 C24 62 35 54 50 54 C65 54 76 62 78 80 Z"


def mark_svg(ink: str = TINTA, seal: str | None = SELO, size: int = 100, *, stroke: float = 3.2,
             seal_r: float = 3.2, head: float = 8, neckline: bool = True, enso: bool = True) -> str:
    """O símbolo em fundo transparente (viewBox 100×100)."""
    parts = []
    if neckline:
        # A gola em V é recortada do corpo, para funcionar sobre qualquer fundo.
        parts.append(
            '<defs><mask id="gola"><rect width="100" height="100" fill="#fff"/>'
            f'<path d="{_NECK}" fill="none" stroke="#000" stroke-width="1.6" '
            'stroke-linejoin="round" stroke-linecap="round"/></mask></defs>')
    if enso:
        parts.append(f'<path d="{_ENSO}" fill="none" stroke="{ink}" stroke-width="{stroke}" '
                     'stroke-linecap="round"/>')
        if seal:
            parts.append(f'<circle cx="72.5" cy="14.5" r="{seal_r}" fill="{seal}"/>')
        parts.append(f'<circle cx="50" cy="40" r="{head}" fill="{ink}"/>')
        mask = ' mask="url(#gola)"' if neckline else ""
        parts.append(f'<path d="{_BODY}" fill="{ink}"{mask}/>')
    else:
        x, y, r = _SMALL_HEAD
        parts.append(f'<circle cx="{x}" cy="{y}" r="{r}" fill="{ink}"/>')
        parts.append(f'<path d="{_SMALL_BODY}" fill="{ink}"/>')
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{size}" height="{size}" '
            f'viewBox="0 0 100 100">{"".join(parts)}</svg>')


def app_icon_svg(px: int) -> str:
    """Ícone de aplicativo: quadrado escuro arredondado, monge em papel e o selo.

    Segue os tamanhos da marca: 128+ completo; 32–64 sem o selo e com traço mais
    grosso; abaixo de 24 só o monge.
    """
    if px >= 96:
        inner = mark_svg(PAPEL, SELO, stroke=4, seal_r=3.6, head=8.5, neckline=False)
        scale = 92 / 128
    elif px >= 48:
        inner = mark_svg(PAPEL, None, stroke=5, head=9, neckline=False)
        scale = 48 / 64
    elif px >= 24:
        inner = mark_svg(PAPEL, None, stroke=7, head=10, neckline=False)
        scale = 0.84
    else:
        inner = mark_svg(PAPEL, None, enso=False, neckline=False)
        scale = 0.86
    body = inner.split(">", 1)[1].rsplit("</svg>", 1)[0]
    offset = (1 - scale) * 50
    radius = 30 / 128 * 100
    return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100">'
            f'<rect width="100" height="100" rx="{radius:.2f}" fill="{NOITE}"/>'
            f'<g transform="translate({offset:.3f} {offset:.3f}) scale({scale:.4f})">{body}</g></svg>')
