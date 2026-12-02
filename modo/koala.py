"""Easter egg: Ctrl+1 (⌘1 no Mac) mostra um coala brincando num galho de eucalipto."""

from .styles import PALETTES

FECHAR = "https://modo.local/acao/fechar-coala"

FRASES = [
    "Até um coala faz uma coisa de cada vez.",
    "Pausa curta. Depois, de volta ao foco.",
    "Respira. Balança. Volta.",
]


def koala_html(theme: str = "claro", frase: int = 0) -> str:
    p = PALETTES.get(theme, PALETTES["claro"])
    texto = FRASES[frase % len(FRASES)]
    return f"""<!doctype html><html lang="pt-BR"><head><meta charset="utf-8"><title>Coala</title>
<style>
html, body {{ margin:0; height:100%; background:{p['surface']}; color:{p['fg']};
  font: 15px/1.4 'Jost', system-ui, -apple-system, 'Segoe UI', sans-serif; overflow:hidden; cursor:pointer;
  user-select:none; }}
a {{ position:absolute; inset:0; display:flex; flex-direction:column; align-items:center; color:inherit;
  text-decoration:none; border:1px solid {p['line2']}; border-radius:20px; box-sizing:border-box; }}
svg {{ width:340px; height:360px; margin-top:6px; overflow:visible; }}
.frase {{ font-size:16px; text-align:center; padding:0 24px; margin-top:-4px; }}
.dica {{ font-size:12px; color:{p['muted']}; margin-top:6px; }}

.coala {{ transform-origin:180px 62px; animation: balanca 1.8s ease-in-out infinite alternate; }}
@keyframes balanca {{ from {{ transform: rotate(-16deg); }} to {{ transform: rotate(16deg); }} }}
.perna-e {{ transform-origin:156px 262px; animation: chuta 0.9s ease-in-out infinite alternate; }}
.perna-d {{ transform-origin:204px 262px; animation: chuta 0.9s ease-in-out infinite alternate-reverse; }}
@keyframes chuta {{ from {{ transform: rotate(-14deg); }} to {{ transform: rotate(18deg); }} }}
.olho {{ transform-box: fill-box; transform-origin:center; animation: pisca 4s infinite; }}
@keyframes pisca {{ 0%, 92%, 100% {{ transform: scaleY(1); }} 95% {{ transform: scaleY(0.1); }} }}
.galho {{ transform-origin:180px 62px; animation: verga 1.8s ease-in-out infinite alternate; }}
@keyframes verga {{ from {{ transform: rotate(-1.5deg); }} to {{ transform: rotate(1.5deg); }} }}
.folha {{ animation: cai 4.5s linear infinite; opacity:0; }}
.folha.f2 {{ animation-delay: 1.5s; }} .folha.f3 {{ animation-delay: 3s; }}
@keyframes cai {{
  0% {{ transform: translate(0, 0) rotate(0deg); opacity:0; }}
  10% {{ opacity:1; }}
  50% {{ transform: translate(26px, 150px) rotate(140deg); }}
  90% {{ opacity:1; }}
  100% {{ transform: translate(-10px, 300px) rotate(300deg); opacity:0; }} }}
.coracao {{ animation: sobe 2.6s ease-out infinite; opacity:0; }}
@keyframes sobe {{ 0% {{ transform: translate(0, 0) scale(.6); opacity:0; }} 20% {{ opacity:1; }}
  100% {{ transform: translate(14px, -46px) scale(1); opacity:0; }} }}
@media (prefers-reduced-motion: reduce) {{ .coala, .perna-e, .perna-d, .olho, .galho, .folha, .coracao {{ animation:none; }}
  .folha, .coracao {{ opacity:0; }} }}
</style></head><body>
<a href="{FECHAR}" aria-label="Fechar o coala">
<svg viewBox="0 0 360 360" role="img" aria-label="Um coala pendurado num galho, balançando">
  <defs>
    <g id="folha"><path d="M0 0 C 8 -10, 22 -10, 30 0 C 22 10, 8 10, 0 0 Z" fill="#7FA37A"/>
      <path d="M2 0 H 28" stroke="#5E7A58" stroke-width="1.2"/></g>
  </defs>

  <!-- folhas caindo -->
  <use href="#folha" class="folha" x="70" y="70"/>
  <use href="#folha" class="folha f2" x="250" y="66"/>
  <use href="#folha" class="folha f3" x="150" y="74"/>

  <!-- galho de eucalipto -->
  <g class="galho">
    <path d="M10 66 C 90 54, 270 54, 350 64" fill="none" stroke="#7A5A3C" stroke-width="13" stroke-linecap="round"/>
    <path d="M300 60 C 318 42, 330 36, 344 32" fill="none" stroke="#7A5A3C" stroke-width="6" stroke-linecap="round"/>
    <use href="#folha" x="318" y="30" transform="rotate(-20 318 30)"/>
    <use href="#folha" x="330" y="46" transform="rotate(25 330 46)"/>
    <use href="#folha" x="16" y="58" transform="rotate(200 16 58)"/>
    <use href="#folha" x="36" y="72" transform="rotate(150 36 72)"/>
  </g>

  <!-- coala -->
  <g class="coala">
    <!-- braços segurando o galho -->
    <path d="M148 64 C 140 90, 136 112, 140 140" stroke="#8E949B" stroke-width="26" stroke-linecap="round" fill="none"/>
    <path d="M212 64 C 220 90, 224 112, 220 140" stroke="#8E949B" stroke-width="26" stroke-linecap="round" fill="none"/>
    <ellipse cx="148" cy="60" rx="15" ry="11" fill="#6F757C"/>
    <ellipse cx="212" cy="60" rx="15" ry="11" fill="#6F757C"/>

    <!-- pernas -->
    <g class="perna-e"><ellipse cx="152" cy="290" rx="17" ry="30" fill="#8E949B"/>
      <ellipse cx="150" cy="316" rx="15" ry="9" fill="#6F757C"/></g>
    <g class="perna-d"><ellipse cx="208" cy="290" rx="17" ry="30" fill="#8E949B"/>
      <ellipse cx="210" cy="316" rx="15" ry="9" fill="#6F757C"/></g>

    <!-- corpo -->
    <ellipse cx="180" cy="224" rx="58" ry="66" fill="#9AA0A7"/>
    <ellipse cx="180" cy="236" rx="36" ry="46" fill="#E6E2DA"/>

    <!-- orelhas -->
    <circle cx="124" cy="104" r="34" fill="#9AA0A7"/>
    <circle cx="124" cy="106" r="21" fill="#F1EDE4"/>
    <circle cx="236" cy="104" r="34" fill="#9AA0A7"/>
    <circle cx="236" cy="106" r="21" fill="#F1EDE4"/>

    <!-- cabeça -->
    <ellipse cx="180" cy="140" rx="58" ry="52" fill="#A6ACB3"/>
    <ellipse class="olho" cx="157" cy="133" rx="5.5" ry="7" fill="#1A1A18"/>
    <ellipse class="olho" cx="203" cy="133" rx="5.5" ry="7" fill="#1A1A18"/>
    <circle cx="159" cy="130" r="1.8" fill="#FFFFFF"/>
    <circle cx="205" cy="130" r="1.8" fill="#FFFFFF"/>
    <ellipse cx="180" cy="156" rx="16" ry="21" fill="#2B2A28"/>
    <ellipse cx="175" cy="148" rx="4" ry="6" fill="#55534F"/>
    <path d="M170 180 Q 180 188, 190 180" fill="none" stroke="#2B2A28" stroke-width="2.5" stroke-linecap="round"/>
    <circle cx="143" cy="158" r="8" fill="#E8A9A0" opacity=".55"/>
    <circle cx="217" cy="158" r="8" fill="#E8A9A0" opacity=".55"/>

    <!-- coraçãozinho -->
    <path class="coracao" d="M268 140 c -4 -6 -14 -2 -10 6 l 10 10 l 10 -10 c 4 -8 -6 -12 -10 -6 z" fill="#B8432F"/>
  </g>
</svg>
<div class="frase">{texto}</div>
<div class="dica">Clique ou aperte Esc para voltar</div>
</a>
</body></html>"""
