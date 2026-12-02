"""O MODO abre, mostra a nova aba e navega."""

from conftest import load


def test_abre_com_nova_aba(win, qtbot):
    assert len(win.tabs) == 1
    qtbot.waitUntil(lambda: win.current_tab().title() == "Nova aba", timeout=15000)


def test_navega_para_pagina_local(win, qtbot, server):
    url, _ = server
    tab = load(qtbot, win, url + "/")
    qtbot.waitUntil(lambda: tab.title() == "Inicio", timeout=10000)
    assert not tab.is_internal()


def test_limite_de_abas(win, qtbot):
    for _ in range(10):
        win.new_tab()
    assert len(win.tabs) == win.max_tabs()
