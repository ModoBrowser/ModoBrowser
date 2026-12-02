# Site do MODO

Página única feita com Bootstrap 5.3, sem etapa de build: abra `index.html` no navegador.

- `index.html`: o site inteiro (estilos e script inclusos)
- `vendor/`: Bootstrap 5.3 (CSS e JS) e o gerador de QR code, em cópia local. Para usar a CDN oficial, troque os
  dois caminhos `vendor/...` pelos links do jsDelivr indicados no comentário do `<head>`.

Para publicar de graça: GitHub Pages (Settings → Pages → pasta `/site`, em repositório
público), Netlify ou Cloudflare Pages arrastando esta pasta.

Os botões de download apontam sempre para a versão mais recente em
`github.com/ModoBrowser/ModoBrowser/releases/latest`. Ao lançar uma versão nova, atualize só
o número da versão e os tamanhos dos arquivos no `index.html`, se mudarem.

## Doações por PIX

A seção "Apoie o MODO" gera o código PIX copia e cola e o QR code na própria página,
já com o valor escolhido. Para ativar, preencha o bloco `APOIO` no fim do `index.html`:

```js
const APOIO = {
  pix: { chave: 'sua-chave-pix', nome: 'Seu Nome', cidade: 'Sua Cidade' },
  link: ''  // opcional: GitHub Sponsors, Ko-fi, PayPal...
};
```

- `chave`: e-mail, telefone com +55, CPF/CNPJ só com números, ou chave aleatória
- `nome` e `cidade`: como aparecem no seu banco (acentos são removidos automaticamente)
- `link`: se preenchido, aparece o botão "Doar com cartão ou PayPal"

Enquanto a chave estiver vazia, a seção mostra um aviso no lugar do QR code e o botão de
copiar fica desativado.
