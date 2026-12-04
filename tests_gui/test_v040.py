"""Grupos por intenção, perfis, janela privada, resumo e marcações, com o app aberto."""

from conftest import close_window, load


def _js(qtbot, tab, code):
    with qtbot.waitCallback(timeout=5000) as cb:
        tab.page.runJavaScript(code, 0, cb)
    return cb.args[0]


def _two_pages(qtbot, win, url):
    load(qtbot, win, url + "/")
    tab = win.new_tab(url + "/outra")
    qtbot.waitUntil(lambda: tab.title() == "Outra", timeout=10000)


def test_grupo_guardar_e_abrir(win, qtbot, server):
    url, _ = server
    _two_pages(qtbot, win, url)
    group = win.save_tabs_as_group("Pesquisa")
    assert [t["url"] for t in group["abas"]] == [url + "/", url + "/outra"]
    for t in list(win.tabs):
        win.close_tab(t)
    before = len(win.tabs)
    win.open_group("Pesquisa")
    assert len(win.tabs) == before + 2
    assert any(e[0] == "Abrir grupo: Pesquisa" for e in win._palette_entries("grupo"))


def test_reflect_oferece_guardar_grupo(win, qtbot, server):
    url, _ = server
    _two_pages(qtbot, win, url)
    win._begin_session("Relatório", 25, [])
    win.end_session()
    win._finish_reflect("sim")
    assert win.group_banner.isVisible()
    win._save_offered_group()
    assert win.store.group("Relatório") is not None


def test_janela_privada(win, qtbot, server):
    url, _ = server
    priv = win.open_window(private=True)
    try:
        qtbot.waitExposed(priv)
        qtbot.waitUntil(lambda: priv.current_tab() is not None and priv.current_tab().title() != "", timeout=15000)
        assert priv.profile.isOffTheRecord()
        assert "privada" in priv.windowTitle().lower()
        assert priv.store.dir != win.store.dir
        load(qtbot, priv, url + "/outra")
        assert priv.store.history == []
        assert not any(h["url"].endswith("/outra") for h in win.store.history)
        folder = priv.store.dir
    finally:
        close_window(qtbot, priv)
    qtbot.waitUntil(lambda: not folder.exists(), timeout=5000)


def test_perfil_em_outra_janela(win, qtbot):
    other = win.new_profile("Trabalho")
    try:
        qtbot.waitExposed(other)
        assert other.windowTitle().endswith("MODO · Trabalho")
        assert other.store.dir.parent.name == "perfis"
        assert other.profile is not win.profile
        assert any(e[0] == "Abrir perfil: Principal" for e in other._palette_entries("perfil"))
        assert any(e[0] == "Abrir perfil: Trabalho" for e in win._palette_entries("perfil"))
    finally:
        close_window(qtbot, other)


def test_resumo_da_pagina(win, qtbot, server):
    url, _ = server
    tab = load(qtbot, win, url + "/artigo")
    win.summarize_page()
    qtbot.waitUntil(lambda: bool(win.last_summary), timeout=10000)
    qtbot.waitUntil(lambda: _js(qtbot, tab, "!!document.getElementById('modo-resumo')"), timeout=5000)


def test_marcar_texto_e_reabrir(win, qtbot, server):
    url, _ = server
    tab = load(qtbot, win, url + "/artigo")
    _js(qtbot, tab, """(() => { const p = document.querySelector('article p'); const r = document.createRange();
        r.setStart(p.firstChild, 0); r.setEnd(p.firstChild, 26);
        getSelection().removeAllRanges(); getSelection().addRange(r); })()""")
    win.mark_selection()
    qtbot.waitUntil(lambda: win.store.page_highlights(url + "/artigo") == ["Texto corrido sobre foco e"], timeout=5000)
    load(qtbot, win, url + "/artigo")  # reabrir: a marcação volta
    qtbot.waitUntil(lambda: _js(qtbot, tab, "document.querySelectorAll('mark.modo-marca').length") > 0, timeout=10000)
    win.show_highlights()
    qtbot.waitUntil(lambda: win.current_tab().title() == "Marcações", timeout=10000)
