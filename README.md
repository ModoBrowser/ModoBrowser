# MODO

**Enter your focus mode.**

Um navegador para fazer uma coisa de cada vez. Minimalista, inteligente, silencioso e contemporâneo.

> MODO não controla o que você faz. Ajuda você a escolher como quer usar seu tempo.

**Menos distrações, mais intenção.** O MODO gira em torno de três momentos:

1. **Enter**: você entra em uma sessão com uma intenção clara.
2. **Focus**: navega com uma interface discreta. As distrações encontram um atrito gentil, nunca uma proibição.
3. **Reflect**: termina com um resumo honesto de como o tempo foi usado.

Feito em Python com PyQt6. O motor por baixo é o Chromium, via QtWebEngine.

**Baixe a versão mais recente em [Releases](https://github.com/ModoBrowser/ModoBrowser/releases/latest).** O site do projeto está na pasta [`site/`](site/).

### Marca

O símbolo é **o monge dentro do ensō**: sentar, respirar, uma coisa de cada vez. A abertura do círculo guarda o selo.

| Cor | Hex |
|---|---|
| Tinta | `#1A1A18` |
| Papel | `#F1EDE4` |
| Noite | `#141413` |
| Selo | `#B8432F` |

O desenho mora em `modo/logo.py`. Os ícones (`modo/assets/`) saem dele com `python scripts/gerar_icones.py` (precisa do `rsvg-convert`). Abaixo de 24 px o ensō sai e fica só o monge.

## Como rodar

Você precisa do Python 3.10 ou mais novo.

```bash
cd navegador
python -m venv .venv

# Windows
.venv\Scripts\activate
# macOS / Linux
source .venv/bin/activate

pip install -r requirements.txt
python main.py
```

Para rodar os testes da lógica (não precisam abrir janela). Os testes de interface (`tests_gui/`) rodam no GitHub Actions com o app aberto numa tela virtual; localmente: `pip install -r requirements-dev.txt` e `python -m pytest`.

Para rodar os testes da lógica (não precisam abrir janela):

```bash
python -m unittest -v
```

## Gerar o executável (Windows, macOS e Linux)

O executável de cada sistema precisa ser gerado **nesse próprio sistema**: o .exe sai de um Windows, o .app de um Mac e o executável Linux de um Linux. Há dois caminhos.

### Caminho 1: GitHub gera os três de uma vez (recomendado)

Você não precisa ter os três computadores.

1. Crie uma conta em github.com e um repositório novo (pode ser privado).
2. Envie esta pasta para o repositório. Pelo site, use "Add file → Upload files" e arraste o conteúdo da pasta, incluindo a pasta `.github`.
3. Abra a aba **Actions**, escolha **Gerar executáveis** e clique em **Run workflow**.
4. Depois de uns 10 a 15 minutos, abra a execução concluída. Em **Artifacts** estarão:
   - `MODO-Windows-X64`: `MODO-Setup-windows.exe` (instalador) e `MODO-windows.zip` (versão portátil)
   - `MODO-macOS-ARM64`: `MODO-macos-arm64.dmg` (Macs com chip M1, M2, M3, M4…)
   - `MODO-macOS-X64`: `MODO-macos-x86_64.dmg` (Macs Intel; também roda nos Macs com chip M)
   - `MODO-Linux-X64`: `MODO-linux.tar.gz`

Para publicar uma versão com página de download, preencha o campo **versao** ao clicar em **Run workflow** (por exemplo `v0.2.0`). Publicar uma tag começando com `v` também funciona. Os arquivos aparecem em **Releases**.

### Caminho 2: gerar no próprio computador

Precisa do Python 3.10 ou mais novo instalado.

| Sistema | Comando (na pasta do projeto) | Resultado em `dist/` |
|---|---|---|
| Windows | `scripts\build_windows.bat` | `MODO\MODO.exe`, `MODO-windows.zip` e, com o [Inno Setup](https://jrsoftware.org/isdl.php) instalado, `MODO-Setup-windows.exe` |
| macOS | `bash scripts/build_mac.sh` | `MODO.app` e `MODO-macos-<arquitetura>.dmg` |
| Linux | `bash scripts/build_linux.sh` | `MODO/MODO` e `MODO-linux.tar.gz` |

O script do Mac gera um app para a arquitetura do Mac em que rodou. Para Macs Intel, gere num Mac Intel.

### Instalar em cada sistema

- **Windows**: rode `MODO-Setup-windows.exe`. Como o app não tem assinatura digital paga, o SmartScreen pode avisar: clique em **Mais informações → Executar assim mesmo**.
- **macOS**: abra o `.dmg` e arraste o MODO para Aplicativos. Na primeira vez, clique com o botão direito no app e escolha **Abrir**. Se aparecer "o app está danificado", rode no Terminal: `xattr -cr /Applications/MODO.app`.
- **Linux**: extraia o `.tar.gz` e rode `./MODO/instalar.sh`. O MODO aparece no menu de aplicativos e também pode ser aberto com o comando `modo`. Em algumas distribuições é preciso instalar `libxcb-cursor0` (`sudo apt install libxcb-cursor0`).

## Como usar

A tela mostra só a página. Todo o resto aparece quando você chama.

| Atalho | O que faz |
|---|---|
| `Ctrl+K` | Barra de comandos: abre sites, faz buscas, troca de aba e executa ações |
| `Ctrl+L` | Barra de comandos já preenchida com o endereço atual |
| Mouse na borda esquerda | Mostra as abas e a fila "Ler depois" |
| `Ctrl+B` | Fixa ou esconde a barra lateral |
| `Ctrl+Shift+F` | Entra ou sai do modo foco |
| `Ctrl+D` | Guarda a página atual em "Ler depois" |
| `Alt+R` | Modo leitura (aperte de novo para sair) |
| `Ctrl+T` / `Ctrl+W` | Nova aba / fechar aba |
| `Ctrl+Tab` | Aba usada antes desta |
| `Ctrl+PgDn` / `Ctrl+PgUp` | Próxima / anterior na ordem |
| `Ctrl+Shift+D` | Dividir a tela |
| `Ctrl+Shift+P` | Janela flutuante |
| `Ctrl+F` | Buscar na página |
| `Ctrl+Shift+T` | Reabrir aba fechada |
| `Ctrl+P` | Salvar em PDF |
| `Ctrl+Shift+S` | Sua semana |
| Botões laterais do mouse | Voltar / avançar |
| `Alt+←` / `Alt+→` | Voltar / avançar |
| `Ctrl+R` ou `F5` | Recarregar |
| `F11` | Tela cheia |
| `Esc` | Fecha a barra de comandos ou a lateral; senão, para o carregamento |

### Uma sessão: Enter, Focus, Reflect

1. **Enter**: uma tela calma cobre a janela e pergunta qual é a sua intenção agora. Você escolhe 25, 50 ou 90 minutos e entra.
2. **Focus**: a intenção e o cronômetro ficam numa faixa discreta no topo, com uma linha fina que avança conforme o tempo passa.
3. Ao abrir um site da lista de distrações, aparece uma tela de pausa com três opções: voltar ao foco, guardar para depois ou liberar por 5 minutos.
4. Notificações de sites ficam guardadas até o fim da sessão.
5. **Reflect**: no fim, uma tela mostra onde o tempo foi, quantas distrações você evitou e pergunta "Você fez o que pretendia?". A resposta fica guardada no histórico.

### Navegação fluida (0.3.0)

- **Continua de onde parou**: as abas da última vez voltam ao abrir (`restaurar_abas`). As que você não abrir só carregam quando forem abertas.
- **Mouse e touchpad**: botões laterais do mouse e deslizar com dois dedos voltam e avançam (`gestos_touchpad`).
- **Ícones e prévia**: cada aba mostra o ícone do site; passar o mouse mostra uma miniatura da página.
- **Ctrl+Tab pela ordem de uso** alterna entre as duas últimas abas; `Ctrl+PgDn` e `Ctrl+PgUp` andam pela ordem.
- **Abas que dormem**: paradas há 15 minutos (`dormir_abas_minutos`), liberam memória e acordam ao serem abertas.
- **Barra de comandos**: completa enquanto você digita (Tab aceita), faz contas (`15% de 230`, `(3+4)*2`), converte unidades (`10 km em mi`, `37 c em f`) e aceita atalhos de busca (`w foco`, `yt aula`, `gh projeto`, `mapa padaria`, `tr texto`), editáveis em `atalhos_busca`.
- **Sugestões de busca** opcionais (`sugestoes_busca`, desligadas por padrão porque enviam o que você digita ao buscador).
- **Carrega antes do clique**: o resultado destacado na barra de comandos começa a carregar antes de você confirmar.
- **Tela dividida** (`Ctrl+Shift+D`) e **janela flutuante** sempre por cima (`Ctrl+Shift+P`), para um vídeo ou uma aula.
- **Transições curtas** na lateral, na barra de comandos e nos avisos (`animacoes`).
- **Foco que flui**: se o MODO fechar no meio de uma sessão, ele oferece continuar; avisa 2 minutos antes do fim; e liga o modo leitura sozinho em artigos durante a sessão (`leitura_automatica`).

### Chegar e dar retorno (0.5.0)

- **Apresentação** na primeira abertura: Entrar, Focar e Refletir em três telas, com o último passo para começar. "Ver a apresentação" na barra de comandos.
- **Enviar sugestão**: escolha o tipo (algo atrapalhou, uma ideia, algo foi bom), escreva e copie o texto, abra no GitHub ou envie por e-mail. A versão do MODO e o sistema vão junto; nenhum site ou dado pessoal. Para ativar o e-mail, preencha `email_sugestoes` no `config.json`.
- **Trazer do Chrome**: favoritos lidos direto do Chrome, Edge, Brave ou Chromium (tela Favoritos, busca na barra de comandos, "Adicionar aos favoritos"). Senhas importadas do `.csv` que o próprio navegador exporta e guardadas no cofre do sistema: DPAPI no Windows, Chaves no macOS, `secret-tool` (libsecret) no Linux. Nenhuma senha fica legível nos arquivos do MODO. **Ctrl+Shift+L** preenche usuário e senha no site; o preenchimento só acontece quando você pede e só em páginas https.

### Organizar e estudar (0.4.0)

- **Grupos por intenção** (Ctrl+Shift+G): guarda as abas abertas com um nome. Ao fim de uma sessão, o MODO oferece guardar as abas como a intenção. Reabra pela nova aba ou pela barra de comandos ("Abrir grupo: …"); as abas só carregam quando você vai a elas.
- **Perfis**: "Novo perfil" na barra de comandos cria um perfil (Trabalho, Pessoal…) com logins, histórico, abas e configurações separados, aberto em outra janela. Os perfis ficam em `~/.modo/perfis`.
- **Janela privada** (Ctrl+Shift+N): cookies e cache só na memória, sem histórico nem abas salvas. Tudo some ao fechar.
- **Resumo da página** (Alt+S): as frases principais do texto, escolhidas no seu computador, sem enviar nada. Opcional: "Ligar resumo com IA" na barra de comandos usa o Claude com a sua chave da API da Anthropic (o texto da página é enviado só quando você pede o resumo).
- **Marcações** (Ctrl+Shift+H): destaca o trecho selecionado. Ele volta marcado quando você reabre a página e aparece na tela "Marcações". Em PDFs ainda não funciona.

### Plugins e extensões

Abra com **Ctrl+Shift+E** (ou "Plugins e extensões" na barra de comandos).

- **Plugins do MODO**: estilos e scripts por site (sempre, só no foco ou fora dele), comandos novos na barra de comandos e reações aos momentos da sessão. Quatro exemplos para instalar com um clique.
- **Extensões do Chrome** (Manifest V3): pelo link da Chrome Web Store, por `.zip`/`.crx` ou por pasta, com as permissões explicadas em português antes de instalar.

Para criar o seu plugin, veja [docs/PLUGINS.md](docs/PLUGINS.md).

### Mais recursos (0.2.0)

- **Só estes sites**: no Enter, escolha os sites da tarefa; todo o resto ganha a pausa gentil.
- **Intenções recentes**: as últimas intenções viram atalhos no Enter e na nova aba.
- **Pausa com respiração**: depois do Reflect, 5 minutos guiados antes da próxima sessão.
- **Respiro antes de liberar**: na tela de pausa, "Abrir por 5 minutos" só aparece depois de 5 segundos.
- **Sua semana** (`Ctrl+Shift+S`): horas de foco, respostas do Reflect, distrações evitadas e sites principais.
- **Downloads** na pasta Downloads do sistema (ou `pasta_downloads` no `config.json`), com progresso na barra lateral.
- **Buscar na página** (`Ctrl+F`), **zoom** (`Ctrl +`, `Ctrl −`, `Ctrl+0`), **salvar em PDF** (`Ctrl+P`) e **reabrir aba** (`Ctrl+Shift+T`).
- **Histórico** pesquisável na barra de comandos (desligue com `guardar_historico`).
- **Bloqueador de anúncios e rastreadores** de terceiros (`bloquear_anuncios`), desligável por site na barra de comandos.
- **Boas-vindas** no primeiro uso e **O que há de novo** depois de cada atualização.

### Visual

A interface usa as cores da marca e muda de tom ao longo do dia: clara de dia, mais quente depois das 19h e escura quando o sistema está em modo escuro. Para fixar um tema, mude `"tema"` em `config.json` para `"claro"`, `"noite"` ou `"escuro"`. O padrão é `"auto"`.

### Atualizações

Ao abrir, no máximo uma vez por dia, o MODO pergunta ao GitHub qual é a versão mais recente. Se houver uma nova, aparece um aviso discreto no canto da tela (nunca durante uma sessão de foco; nesse caso ele espera o Reflect).

- **Windows**: o botão **Atualizar** baixa o instalador, confere a impressão digital SHA-256 publicada em `SHA256SUMS.txt` e instala em silêncio. O MODO fecha e abre de novo sozinho.
- **macOS e Linux**: o botão **Baixar** abre o download do arquivo certo para o seu computador (chip M ou Intel, no Mac).
- Na barra de comandos, **Procurar atualizações** verifica na hora.
- Para desligar, mude `"verificar_atualizacoes"` para `false` no `config.json`. A verificação só consulta a página de versões do GitHub e não envia nenhum dado seu.

### Outras regras do MODO

- **Limite de abas** (5 por padrão). Links que um site tenta abrir em nova aba quando o limite já foi atingido vão direto para "Ler depois".
- **Arquivamento automático**: abas sem uso por 6 horas vão para "Ler depois" e fecham sozinhas.

## Configuração

Na primeira execução é criada a pasta `~/.modo` (no Windows, `C:\Users\<você>\.modo`) com:

- `config.json`: tema, verificação de atualizações, buscador, limite de abas, horas até arquivar, minutos de liberação e a lista de distrações
- `ler_depois.json`: sua fila de leitura
- `sessoes.json`: histórico das sessões de foco, com a resposta do Reflect

Pela barra de comandos, "Abrir configurações" abre o `config.json`. Reinicie o MODO depois de editar. Para guardar os dados em outro lugar, defina a variável de ambiente `MODO_HOME`.

## Estrutura do código

```
main.py              ponto de entrada
modo.spec            receita do PyInstaller (os três sistemas)
scripts/             scripts de geração para Windows, macOS e Linux
packaging/           instalador do Windows (Inno Setup) e atalho do Linux
.github/workflows/   automação que gera os três executáveis no GitHub
modo/
  window.py          janela principal: abas, navegação, bloqueio, sessão, atalhos
  widgets.py         barra lateral, barra de comandos, aviso, telas Enter e Reflect
  session.py         lógica da sessão de foco (sem Qt)
  config.py          leitura e gravação dos arquivos em ~/.modo
  pages.py           HTML da nova aba e da tela de pausa
  reader.py          script do modo leitura
  util.py            funções de endereço, domínio e formatação
  versoes.py         regras de atualização (versões, instalador certo, SHA-256)
  updater.py         atualizador: consulta o GitHub, baixa, confere e instala
  koala.py           easter egg do Ctrl+1
  logo.py            o símbolo da marca (monge no ensō) em SVG
  assets/            ícones do app (.png, .ico, .icns, .svg)
  styles.py          paletas (claro, noite, escuro) e visual da interface
tests/
  test_logica.py     testes da parte sem Qt
```

As páginas internas usam links `https://modo.local/acao/...`. Esses links nunca saem para a internet: `ModoPage.acceptNavigationRequest` os intercepta e chama `MainWindow.handle_action`.

## Próximos passos sugeridos

- Pré-visualização de link com Shift+clique
- Bloqueio de anúncios (lista de filtros com `QWebEngineUrlRequestInterceptor`)
- Gerenciador de downloads (`QWebEngineProfile.downloadRequested`)
- Gráfico semanal das sessões a partir do `sessoes.json`
- Assinatura digital (Windows e Apple) para os avisos de segurança sumirem

## Problemas comuns

- **Linux, a tela fica em branco ou o app fecha ao abrir**: tente `QTWEBENGINE_CHROMIUM_FLAGS="--disable-gpu" python main.py`.
- **Linux, o executável não abre (erro de sandbox, comum no Ubuntu 24.04 ou mais novo)**: rode `QTWEBENGINE_DISABLE_SANDBOX=1 modo`. Isso desliga uma camada de isolamento do motor, então use só se precisar.
- **Windows, antivírus bloqueia o MODO.exe**: executáveis do PyInstaller sem assinatura às vezes dão falso positivo. Use o instalador ou adicione uma exceção.
