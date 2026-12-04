"""O que há de novo em cada versão: aparece uma vez depois de atualizar."""

NOTAS = {
    "0.5.0": [
        ("Traga seus favoritos e senhas", "Favoritos direto do Chrome, Edge ou Brave. Senhas pelo arquivo exportado, guardadas no cofre do seu sistema. Ctrl+Shift+L preenche no site."),
        ("Enviar sugestão", "Conte o que funcionou e o que atrapalhou, direto do MODO. A versão vai junto; nenhum dado seu."),
        ("Apresentação", "Entrar, Focar e Refletir em três telas. Reveja quando quiser: “Ver a apresentação” na barra de comandos."),
        ("Mais seguro", "Sites comuns não conseguem mais acionar comandos internos do MODO."),
    ],
    "0.4.0": [
        ("Grupos por intenção", "Guarde as abas de uma tarefa com um nome (Ctrl+Shift+G) e reabra tudo depois. Ao fim de uma sessão, o MODO oferece guardar."),
        ("Perfis", "Trabalho e Pessoal separados: logins, histórico e abas de cada um, em janelas próprias. “Novo perfil” na barra de comandos."),
        ("Janela privada", "Ctrl+Shift+N abre uma janela que não guarda histórico, cookies nem abas."),
        ("Resumo da página", "Alt+S resume o texto principal no seu computador, sem enviar nada. Se quiser, ligue o resumo com IA."),
        ("Marcações", "Selecione um trecho e aperte Ctrl+Shift+H. Ele volta marcado quando você reabre a página, e fica reunido em “Marcações”."),
    ],
    "0.3.0": [
        ("Continua de onde parou", "Ao abrir, o MODO restaura suas abas. As que você não abrir não carregam, então ele abre rápido."),
        ("Mouse e touchpad", "Os botões laterais do mouse e o deslizar de dois dedos voltam e avançam."),
        ("Abas mais claras", "Ícone de cada site na lateral e prévia da página ao passar o mouse."),
        ("Ctrl+Tab pela ordem de uso", "Alterna entre as duas últimas abas, como o Alt+Tab do sistema."),
        ("Abas que dormem", "Abas paradas liberam memória e acordam quando você volta a elas."),
        ("Barra de comandos mais esperta", "Completa enquanto você digita, faz contas (15% de 230), converte unidades e aceita atalhos: “w foco” busca na Wikipédia."),
        ("Tela dividida e janela flutuante", "Duas páginas lado a lado (Ctrl+Shift+D) ou um vídeo sempre por cima (Ctrl+Shift+P)."),
        ("Plugins e extensões", "Instale extensões do Chrome ou plugins do MODO que mudam sites, criam comandos e reagem ao foco (Ctrl+Shift+E)."),
        ("Foco que flui", "Se o MODO fechar no meio de uma sessão, ele oferece continuar. Aviso 2 minutos antes do fim e modo leitura automático em artigos."),
    ],
    "0.2.0": [
        ("Só estes sites", "No Enter, escolha os sites da tarefa: todo o resto ganha a pausa gentil."),
        ("Intenções recentes", "Suas últimas intenções viram atalhos de um clique na nova aba e no Enter."),
        ("Pausa com respiração", "Ao fim de uma sessão, 5 minutos para respirar antes da próxima."),
        ("Sua semana", "Horas de foco, intenções cumpridas e o que mais tirou sua atenção nos últimos 7 dias."),
        ("Downloads", "Arquivos baixados vão para a sua pasta Downloads, com o progresso na barra lateral."),
        ("Buscar, zoom e PDF", "Ctrl+F busca na página, Ctrl + e Ctrl − ajustam o zoom e Ctrl+P salva em PDF."),
        ("Reabrir aba e histórico", "Ctrl+Shift+T traz de volta a última aba; o histórico aparece na barra de comandos."),
        ("Menos anúncios", "Anúncios e rastreadores conhecidos são bloqueados. Dá para desligar por site."),
    ],
}


def notes_for(version: str) -> list[tuple[str, str]]:
    return NOTAS.get(version, [])
