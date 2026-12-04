# Plugins do MODO

Um plugin é uma pasta dentro de `~/.modo/plugins` com um arquivo `plugin.json`.
Abra a tela **Plugins e extensões** (Ctrl+Shift+E) e clique em *Abrir a pasta de plugins*.
Depois de criar ou mudar um plugin, abra a tela de novo e ative-o.

## O plugin.json

```json
{
  "nome": "Meu plugin",
  "descricao": "O que ele faz, em uma frase.",
  "versao": "1.0",
  "sites": ["youtube.com", "*.wikipedia.org"],
  "quando": "em_sessao",
  "estilo": "estilo.css",
  "script": "script.js",
  "comandos": [
    {"nome": "Abrir o dicionário", "abrir": "https://www.dicio.com.br/"},
    {"nome": "Ir ao topo", "js": "window.scrollTo({ top: 0, behavior: 'smooth' })"}
  ],
  "eventos": {
    "entrar_foco": {"mensagem": "Celular longe?"},
    "sair_foco": {"abrir": "https://exemplo.com/diario"},
    "reflect": {"mensagem": "Beba um copo de água."}
  }
}
```

Todos os campos são opcionais, menos `nome`.

| Campo | O que faz |
|---|---|
| `sites` | Onde o estilo e o script rodam. `youtube.com` vale também para `www.youtube.com`. Use `"*"` para todos os sites. |
| `quando` | `sempre` (padrão), `em_sessao` (só durante o modo foco) ou `fora_de_sessao`. |
| `estilo` | Arquivo CSS aplicado à página. |
| `script` | Arquivo JavaScript que roda quando a página termina de carregar. |
| `comandos` | Entradas novas na barra de comandos (Ctrl+K). `abrir` abre um endereço ou busca; `js` roda um trecho na página atual. |
| `eventos` | Reações aos momentos da sessão: `entrar_foco`, `sair_foco` e `reflect`. `mensagem` mostra um aviso; `abrir` abre uma aba. |

## Regras

- O script roda num "mundo" separado do site: ele vê e muda a página, mas o site não vê o plugin.
- Cada arquivo pode ter até 512 KB e precisa estar dentro da pasta do plugin.
- Plugins não rodam nas telas internas do MODO.

## Exemplos

A tela de plugins oferece quatro exemplos para instalar com um clique. O código deles está em
[`modo/plugins_exemplo`](../modo/plugins_exemplo):

- **Sem distrações no YouTube**: durante o foco, esconde comentários, recomendações, Shorts e o feed.
- **Tempo de leitura**: em artigos longos, mostra quanto tempo a leitura deve levar.
- **Lembrete de água**: um lembrete ao entrar no foco e no Reflect.
- **Dicionário e atalhos**: comandos novos na barra de comandos.

# Extensões do Chrome

O MODO instala extensões do Chrome que usam **Manifest V3** (precisa do motor Qt 6.10 ou mais novo, que já vem no instalador).
Na tela **Plugins e extensões**:

- cole o link da extensão na Chrome Web Store e clique em *Instalar*; ou
- instale de um arquivo `.zip` ou `.crx`, ou de uma pasta descompactada.

Antes de instalar, o MODO mostra em português o que a extensão poderá fazer (ler os sites que você visita,
ver suas abas, guardar dados…). Depois dá para desativar, remover ou abrir a janela da extensão, que também
aparece na barra de comandos como "Extensão: nome".

Algumas extensões usam recursos do Chrome que o motor do MODO ainda não tem e podem funcionar só em parte.
