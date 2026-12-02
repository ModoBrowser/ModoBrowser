"""O que há de novo em cada versão: aparece uma vez depois de atualizar."""

NOTAS = {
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
