"""Modo leitura: script injetado na página para deixar só o texto principal."""

READER_JS = r"""
(() => {
  const root = document.documentElement;
  if (root.dataset.modoReader === "1") { location.reload(); return "off"; }

  const score = (el) => {
    let s = 0;
    el.querySelectorAll("p").forEach(p => { s += p.innerText.trim().length; });
    return s;
  };
  let best = document.querySelector("article") || document.querySelector("main")
          || document.querySelector("[role=main]");
  if (!best || score(best) < 400) {
    let max = 0;
    document.querySelectorAll("div, section").forEach(el => {
      const s = score(el);
      if (s > max * 1.2 && s > 400) { max = s; best = el; }
    });
  }
  if (!best) return "none";

  const clone = best.cloneNode(true);
  clone.querySelectorAll(
    "script, style, iframe, nav, aside, form, button, footer, noscript, svg, " +
    "[class*=share], [class*=social], [class*=related], [class*=comment], " +
    "[class*=newsletter], [class*=promo], [class*=advert], [id*=ad-], [class*=cookie]"
  ).forEach(n => n.remove());
  clone.querySelectorAll("*").forEach(n => { n.removeAttribute("style"); n.removeAttribute("class"); });

  const title = (document.querySelector("h1") || {}).innerText || document.title;
  const dark = matchMedia("(prefers-color-scheme: dark)").matches;
  document.head.innerHTML = '<meta charset="utf-8"><title>' + document.title + '</title>';
  const style = document.createElement("style");
  style.textContent = `
    body { margin:0; background:${dark ? "#1c1b19" : "#f7f4ec"}; color:${dark ? "#e8e5de" : "#2b2a27"};
           font: 20px/1.75 Georgia, "Times New Roman", serif; }
    .modo-reader { max-width: 680px; margin: 0 auto; padding: 64px 24px 120px; }
    .modo-reader h1 { font-size: 36px; line-height: 1.25; margin: 0 0 32px; }
    img, video, figure { max-width: 100%; height: auto; }
    a { color: inherit; }
    pre, code { font-size: 15px; white-space: pre-wrap; }`;
  document.head.appendChild(style);
  document.body.innerHTML = "";
  const wrap = document.createElement("div");
  wrap.className = "modo-reader";
  const h = document.createElement("h1");
  h.textContent = title;
  wrap.appendChild(h);
  clone.querySelectorAll("h1").forEach((n, i) => { if (i === 0 && n.innerText === title) n.remove(); });
  wrap.appendChild(clone);
  document.body.appendChild(wrap);
  root.dataset.modoReader = "1";
  scrollTo(0, 0);
  return "on";
})();
"""


# Durante uma sessão de foco: liga o modo leitura sozinho só em páginas que são
# claramente artigos (muito texto corrido) e nunca em apps, formulários ou vídeos.
READER_AUTO_JS = """
(() => {
  const root = document.documentElement;
  if (root.dataset.modoReader === "1") return "skip";
  if (document.querySelector('[contenteditable=""], [contenteditable="true"], textarea, input[type=password], video, canvas'))
    return "skip";
  const len = sel => { let s = 0; document.querySelectorAll(sel).forEach(p => { s += p.innerText.trim().length; }); return s; };
  if (len("article p, main p, [role=main] p") < 2500 && len("p") < 4000) return "skip";
  return """ + READER_JS.strip().rstrip(";") + """;
})();
"""
