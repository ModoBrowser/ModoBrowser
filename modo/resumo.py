"""Resumo de página e marcação de texto.

O resumo padrão é feito no computador, sem enviar nada para a internet: escolhe as frases
que mais concentram as palavras importantes do texto. Se a pessoa ligar "resumo_ia" e
informar uma chave da Anthropic, o MODO pede o resumo ao Claude.
"""

from __future__ import annotations

import json
import re
from collections import Counter

STOPWORDS = set("""
a à ao aos as às até com como da das de dela dele deles depois do dos e é ela elas ele eles em entre era
essa esse esta este eu foi for há isso isto já la lhe mais mas me mesmo meu minha muito na nas não nem
no nos nós num numa o os ou para pela pelas pelo pelos por porque qual quando que quem se sem ser será
seu seus só sua suas também te tem têm ter um uma umas uns você vocês vai são está estão foram sobre
the of and to in is it that for on with as was are be by this an at or from have has not but they their
""".split())

_SENTENCE = re.compile(r"(?<=[.!?…])\s+(?=[A-ZÁÉÍÓÚÂÊÔÃÕÇ0-9“\"'(])")
_WORD = re.compile(r"[A-Za-zÀ-ÿ0-9]{3,}")


def split_sentences(text: str) -> list[str]:
    text = re.sub(r"\s+", " ", text).strip()
    return [s.strip() for s in _SENTENCE.split(text) if s.strip()]


def summarize(text: str, max_sentences: int = 5) -> list[str]:
    """Escolhe as frases mais representativas, na ordem em que aparecem no texto."""
    sentences = [s for s in split_sentences(text) if 20 <= len(s) <= 400]
    if len(sentences) <= max_sentences:
        return sentences
    words = [w.lower() for w in _WORD.findall(text)]
    freq = Counter(w for w in words if w not in STOPWORDS)
    if not freq:
        return sentences[:max_sentences]
    top = freq.most_common(1)[0][1]

    def score(i: int, s: str) -> float:
        tokens = [w.lower() for w in _WORD.findall(s)]
        if not tokens:
            return 0.0
        value = sum(freq.get(w, 0) / top for w in tokens if w not in STOPWORDS) / (len(tokens) ** 0.6)
        if i < 3:  # o começo do texto costuma apresentar o assunto
            value *= 1.25
        return value

    ranked = sorted(range(len(sentences)), key=lambda i: score(i, sentences[i]), reverse=True)
    return [sentences[i] for i in sorted(ranked[:max_sentences])]


def reading_minutes(text: str) -> int:
    return max(1, round(len(text.split()) / 220))


# --- IA (opcional) --------------------------------------------------------
AI_URL = "https://api.anthropic.com/v1/messages"
AI_MAX_CHARS = 60_000


def ai_request_body(title: str, text: str, model: str) -> bytes:
    prompt = ("Resuma a página abaixo em português do Brasil, em no máximo 5 tópicos curtos e objetivos. "
              "Responda só com os tópicos, um por linha, começando com '- '.\n\n"
              f"Título: {title}\n\n{text[:AI_MAX_CHARS]}")
    return json.dumps({"model": model, "max_tokens": 600,
                       "messages": [{"role": "user", "content": prompt}]}).encode()


def parse_ai_response(raw: bytes) -> list[str]:
    data = json.loads(raw)
    text = "".join(part.get("text", "") for part in data.get("content", []) if part.get("type") == "text")
    lines = [re.sub(r"^[-•*\d.)\s]+", "", line).strip() for line in text.splitlines()]
    return [line for line in lines if line]


# --- JavaScript que roda nas páginas (mundo isolado) -----------------------
# Pega o texto principal da página.
EXTRACT_JS = r"""
(() => {
  const pick = document.querySelector('article') || document.querySelector('main') || document.body;
  if (!pick) return JSON.stringify({title: document.title, text: ''});
  const clone = pick.cloneNode(true);
  clone.querySelectorAll('script,style,noscript,nav,aside,footer,header,form,button,svg,figure figcaption')
       .forEach(e => e.remove());
  const blocks = [...clone.querySelectorAll('p,li,h2,h3,blockquote')].map(e => e.innerText.trim()).filter(Boolean);
  const text = (blocks.join(' ').length > 400 ? blocks.join('\n') : clone.innerText || '').trim();
  return JSON.stringify({title: document.title, text: text.slice(0, 200000)});
})()
"""


def panel_js(title: str, items: list[str], note: str, colors: dict) -> str:
    """Mostra o resumo num cartão por cima da página (some com Esc ou no X)."""
    data = json.dumps({"title": title, "items": items, "note": note, "c": colors})
    return r"""
(() => {
  const d = %s;
  const old = document.getElementById('modo-resumo'); if (old) old.remove();
  const host = document.createElement('div'); host.id = 'modo-resumo';
  host.style.cssText = 'all:initial;position:fixed;top:16px;right:16px;z-index:2147483647;';
  const root = host.attachShadow({mode: 'open'});
  root.innerHTML = `<style>
    .card{box-sizing:border-box;width:min(380px,calc(100vw - 32px));max-height:calc(100vh - 32px);overflow:auto;
      background:${d.c.bg};color:${d.c.fg};border:1px solid ${d.c.line};border-radius:16px;padding:18px 20px;
      font:15px/1.55 system-ui,-apple-system,"Segoe UI",sans-serif;box-shadow:0 18px 50px rgba(0,0,0,.18);}
    .top{display:flex;justify-content:space-between;align-items:center;gap:8px;margin-bottom:6px}
    .eb{font-size:11px;letter-spacing:.14em;text-transform:uppercase;color:${d.c.accent}}
    button{all:unset;cursor:pointer;color:${d.c.muted};font-size:18px;line-height:1;padding:2px 6px;border-radius:6px}
    button:hover{color:${d.c.fg}}
    h2{font:400 18px/1.3 Georgia,serif;margin:4px 0 10px}
    ul{margin:0;padding-left:18px} li{margin:0 0 8px}
    .note{font-size:12px;color:${d.c.muted};margin-top:10px}</style>
    <div class="card" role="dialog" aria-label="Resumo"><div class="top"><span class="eb">Resumo</span>
    <button title="Fechar (Esc)">×</button></div><h2></h2><ul></ul><div class="note"></div></div>`;
  root.querySelector('h2').textContent = d.title;
  const ul = root.querySelector('ul');
  d.items.forEach(t => { const li = document.createElement('li'); li.textContent = t; ul.appendChild(li); });
  root.querySelector('.note').textContent = d.note;
  const close = () => { host.remove(); document.removeEventListener('keydown', onKey, true); };
  const onKey = e => { if (e.key === 'Escape') close(); };
  root.querySelector('button').onclick = close;
  document.addEventListener('keydown', onKey, true);
  document.documentElement.appendChild(host);
  return 'ok';
})()
""" % data


# Marcação de texto: envolve cada pedaço do trecho num <mark>, mesmo que ele atravesse
# vários parágrafos ou negritos.
_MARK_CORE = r"""
window.__modoMark = window.__modoMark || function (range, color) {
  const nodes = [];
  const root = range.commonAncestorContainer.nodeType === 3 ? range.commonAncestorContainer.parentNode
                                                              : range.commonAncestorContainer;
  const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
  for (let n = walker.currentNode; n; n = walker.nextNode()) {
    if (n.nodeType === 3 && range.intersectsNode(n) && n.textContent.trim()) nodes.push(n);
  }
  nodes.forEach(n => {
    let start = n === range.startContainer ? range.startOffset : 0;
    let end = n === range.endContainer ? range.endOffset : n.textContent.length;
    if (end <= start) return;
    if (start > 0) { n = n.splitText(start); end -= start; }
    if (end < n.textContent.length) n.splitText(end);
    const m = document.createElement('mark');
    m.className = 'modo-marca';
    m.style.cssText = 'background:' + color + ';color:inherit;border-radius:2px;padding:0 1px;';
    n.parentNode.insertBefore(m, n); m.appendChild(n);
  });
  return nodes.length;
};
"""


def mark_selection_js(color: str) -> str:
    """Marca o que está selecionado e devolve o texto (ou '' se nada estiver selecionado)."""
    return _MARK_CORE + r"""
(() => {
  const sel = window.getSelection();
  if (!sel || sel.isCollapsed || !sel.toString().trim()) return '';
  const text = sel.toString().replace(/\s+/g, ' ').trim();
  window.__modoMark(sel.getRangeAt(0), %s);
  sel.removeAllRanges();
  return text;
})()
""" % json.dumps(color)


def restore_marks_js(texts: list[str], color: str) -> str:
    """Encontra de novo os trechos marcados (ao reabrir a página) e marca."""
    return _MARK_CORE + r"""
(() => {
  if (document.querySelector('mark.modo-marca')) return 0;
  const wanted = %s, color = %s;
  const norm = s => s.replace(/\s+/g, ' ');
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  const nodes = []; let full = '';
  for (let n = walker.nextNode(); n; n = walker.nextNode()) {
    const p = n.parentNode && n.parentNode.nodeName;
    if (p === 'SCRIPT' || p === 'STYLE' || p === 'NOSCRIPT') continue;
    nodes.push({n, start: full.length}); full += n.textContent;
  }
  // mapa: posição no texto normalizado -> posição no texto original
  let flat = '', map = [];
  for (let i = 0; i < full.length; i++) {
    const ch = /\s/.test(full[i]) ? ' ' : full[i];
    if (ch === ' ' && flat.endsWith(' ')) continue;
    flat += ch; map.push(i);
  }
  const locate = pos => { let lo = 0, hi = nodes.length - 1;
    while (lo < hi) { const mid = (lo + hi + 1) >> 1; if (nodes[mid].start <= pos) lo = mid; else hi = mid - 1; }
    return nodes[lo]; };
  let found = 0;
  const ranges = [];
  wanted.forEach(t => {
    const at = flat.indexOf(norm(t)); if (at < 0) return;
    const a = map[at], b = map[at + norm(t).length - 1] + 1;
    const s = locate(a), e = locate(b - 1);
    const r = document.createRange();
    r.setStart(s.n, a - s.start); r.setEnd(e.n, b - e.start);
    ranges.push(r);
  });
  ranges.reverse().forEach(r => { if (window.__modoMark(r, color)) found++; });
  return found;
})()
""" % (json.dumps(texts), json.dumps(color))
