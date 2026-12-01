# Foco

Um navegador feito para fazer **uma coisa de cada vez**. A interface fica escondida, as distrações ganham um atrito gentil e cada sessão termina com um resumo honesto de onde o tempo foi.

Feito em Python com PyQt6. O motor por baixo é o Chromium, via QtWebEngine.

## Como rodar

Você precisa do Python 3.10 ou mais novo.

```bash
cd foco-navegador
python -m venv .venv

# Windows
.venv\Scripts\activate
# macOS / Linux
source .venv/bin/activate

pip install -r requirements.txt
python main.py
```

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
   - `Foco-Windows`: `Foco-Setup-windows.exe` (instalador) e `Foco-windows.zip` (versão portátil)
   - `Foco-macOS`: `Foco-macos.dmg` (Macs com Apple Silicon: M1, M2, M3, M4…)
   - `Foco-Linux`: `Foco-linux.tar.gz`

Para publicar uma versão com página de download, crie uma tag começando com `v` (por exemplo `v0.1.0`). Os arquivos aparecem em **Releases**.

### Caminho 2: gerar no próprio computador

Precisa do Python 3.10 ou mais novo instalado.

| Sistema | Comando (na pasta do projeto) | Resultado em `dist/` |
|---|---|---|
| Windows | `scripts\build_windows.bat` | `Foco\Foco.exe`, `Foco-windows.zip` e, com o [Inno Setup](https://jrsoftware.org/isdl.php) instalado, `Foco-Setup-windows.exe` |
| macOS | `bash scripts/build_mac.sh` | `Foco.app` e `Foco-macos.dmg` |
| Linux | `bash scripts/build_linux.sh` | `Foco/Foco` e `Foco-linux.tar.gz` |

O script do Mac gera um app para a arquitetura do Mac em que rodou. Para Macs Intel, gere num Mac Intel.

### Instalar em cada sistema

- **Windows**: rode `Foco-Setup-windows.exe`. Como o app não tem assinatura digital paga, o SmartScreen pode avisar: clique em **Mais informações → Executar assim mesmo**.
- **macOS**: abra o `.dmg` e arraste o Foco para Aplicativos. Na primeira vez, clique com o botão direito no app e escolha **Abrir**. Se aparecer "o app está danificado", rode no Terminal: `xattr -cr /Applications/Foco.app`.
- **Linux**: extraia o `.tar.gz` e rode `./Foco/instalar.sh`. O Foco aparece no menu de aplicativos e também pode ser aberto com o comando `foco`. Em algumas distribuições é preciso instalar `libxcb-cursor0` (`sudo apt install libxcb-cursor0`).

## Como usar

A tela mostra só a página. Todo o resto aparece quando você chama.

| Atalho | O que faz |
|---|---|
| `Ctrl+K` | Barra de comandos: abre sites, faz buscas, troca de aba e executa ações |
| `Ctrl+L` | Barra de comandos já preenchida com o endereço atual |
| Mouse na borda esquerda | Mostra as abas e a fila "Ler depois" |
| `Ctrl+B` | Fixa ou esconde a barra lateral |
| `Ctrl+Shift+F` | Começa ou encerra uma sessão de foco |
| `Ctrl+D` | Guarda a página atual em "Ler depois" |
| `Alt+R` | Modo leitura (aperte de novo para sair) |
| `Ctrl+T` / `Ctrl+W` | Nova aba / fechar aba |
| `Ctrl+Tab` | Próxima aba |
| `Alt+←` / `Alt+→` | Voltar / avançar |
| `Ctrl+R` ou `F5` | Recarregar |
| `F11` | Tela cheia |
| `Esc` | Fecha a barra de comandos ou a lateral; senão, para o carregamento |

### Sessão de foco

1. Escreva sua intenção ("terminar o relatório") e escolha 25, 50 ou 90 minutos.
2. A intenção e o cronômetro ficam numa faixa discreta no topo.
3. Ao abrir um site da lista de distrações, aparece uma tela calma com três opções: voltar ao foco, guardar para depois ou liberar por 5 minutos.
4. Notificações de sites ficam guardadas e aparecem só no resumo.
5. No fim, um resumo mostra o tempo em cada site e quantas distrações você evitou.

### Outras regras do Foco

- **Limite de abas** (5 por padrão). Links que um site tenta abrir em nova aba quando o limite já foi atingido vão direto para "Ler depois".
- **Arquivamento automático**: abas sem uso por 6 horas vão para "Ler depois" e fecham sozinhas.

## Configuração

Na primeira execução é criada a pasta `~/.foco` (no Windows, `C:\Users\<você>\.foco`) com:

- `config.json`: buscador, limite de abas, horas até arquivar, minutos de liberação e a lista de distrações
- `ler_depois.json`: sua fila de leitura
- `sessoes.json`: histórico das sessões de foco

Pela barra de comandos, "Abrir configurações" abre o `config.json`. Reinicie o Foco depois de editar. Para guardar os dados em outro lugar, defina a variável de ambiente `FOCO_HOME`.

## Estrutura do código

```
main.py              ponto de entrada
foco.spec            receita do PyInstaller (os três sistemas)
scripts/             scripts de geração para Windows, macOS e Linux
packaging/           instalador do Windows (Inno Setup) e atalho do Linux
.github/workflows/   automação que gera os três executáveis no GitHub
foco/
  window.py          janela principal: abas, navegação, bloqueio, sessão, atalhos
  widgets.py         barra lateral, barra de comandos, aviso, diálogos
  session.py         lógica da sessão de foco (sem Qt)
  config.py          leitura e gravação dos arquivos em ~/.foco
  pages.py           HTML da nova aba e da tela de pausa
  reader.py          script do modo leitura
  util.py            funções de endereço, domínio e formatação
  assets/            ícone do app (.png, .ico, .icns)
  styles.py          visual da interface (QSS)
tests/
  test_logica.py     testes da parte sem Qt
```

As páginas internas usam links `https://foco.local/acao/...`. Esses links nunca saem para a internet: `FocoPage.acceptNavigationRequest` os intercepta e chama `MainWindow.handle_action`.

## Próximos passos sugeridos

- Tema noturno que escurece e esquenta a interface depois das 19h
- Pré-visualização de link com Shift+clique
- Bloqueio de anúncios (lista de filtros com `QWebEngineUrlRequestInterceptor`)
- Gerenciador de downloads (`QWebEngineProfile.downloadRequested`)
- Gráfico semanal das sessões a partir do `sessoes.json`
- Assinatura digital (Windows e Apple) para os avisos de segurança sumirem

## Problemas comuns

- **Linux, a tela fica em branco ou o app fecha ao abrir**: tente `QTWEBENGINE_CHROMIUM_FLAGS="--disable-gpu" python main.py`.
- **Linux, o executável não abre (erro de sandbox, comum no Ubuntu 24.04 ou mais novo)**: rode `QTWEBENGINE_DISABLE_SANDBOX=1 foco`. Isso desliga uma camada de isolamento do motor, então use só se precisar.
- **Windows, antivírus bloqueia o Foco.exe**: executáveis do PyInstaller sem assinatura às vezes dão falso positivo. Use o instalador ou adicione uma exceção.
