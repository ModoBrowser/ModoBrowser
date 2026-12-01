# Site do MODO

Página única feita com Bootstrap 5.3, sem etapa de build: abra `index.html` no navegador.

- `index.html`: o site inteiro (estilos e script inclusos)
- `vendor/`: Bootstrap 5.3 (CSS e JS) em cópia local. Para usar a CDN oficial, troque os
  dois caminhos `vendor/...` pelos links do jsDelivr indicados no comentário do `<head>`.

Para publicar de graça: GitHub Pages (Settings → Pages → pasta `/site`, em repositório
público), Netlify ou Cloudflare Pages arrastando esta pasta.

Os botões de download apontam para a Release v0.1.0 em
`github.com/joaobaptista/navegador/releases`. Ao lançar uma versão nova, atualize a
constante `FILE` e os tamanhos no fim do `index.html`.
