"""Recursos da v0.2.0, testados com o MODO aberto de verdade."""

import json

from PyQt6.QtCore import QUrl

from conftest import close_window, load


def title_is(win, text):
    return lambda: win.current_tab() is not None and win.current_tab().title() == text


# --- Básico -----------------------------------------------------------------
def test_zoom(win):
    win.zoom(0.1)
    assert abs(win.current_tab().view.zoomFactor() - 1.1) < 0.01
    win.zoom(-0.3)
    assert abs(win.current_tab().view.zoomFactor() - 0.8) < 0.01
    win.zoom(None)
    assert win.current_tab().view.zoomFactor() == 1.0


def test_buscar_na_pagina(win, qtbot, server):
    url, _ = server
    load(qtbot, win, url + "/")
    win.open_find()
    assert win.find_bar.isVisible()
    win.find_bar.edit.setText("foco")
    qtbot.waitUntil(lambda: win.find_bar.count.text().endswith("/3"), timeout=10000)
    win.close_find()
    assert not win.find_bar.isVisible()


def test_reabrir_aba(win, qtbot, server):
    url, _ = server
    load(qtbot, win, url + "/outra")
    win.new_tab()
    win.close_tab(win.tabs[0])
    assert len(win.tabs) == 1 and win.closed_tabs
    win.reopen_tab()
    qtbot.waitUntil(lambda: win.current_tab().page.url().toString().endswith("/outra"), timeout=10000)


def test_historico(win, qtbot, server):
    url, _ = server
    tab = load(qtbot, win, url + "/")
    qtbot.waitUntil(lambda: tab.title() == "Inicio", timeout=10000)
    qtbot.waitUntil(lambda: bool(win.store.search_history("inicio")), timeout=10000)
    labels = [e[0] for e in win._palette_entries("inicio")]
    assert any(label.startswith("Histórico: Inicio") for label in labels)


def test_download(win, qtbot, server, home):
    url, _ = server
    load(qtbot, win, url + "/")
    win.current_tab().page.runJavaScript("document.getElementById('baixar').click()")
    destino = home / "downloads" / "arquivo.txt"
    qtbot.waitUntil(lambda: bool(win.downloads) and win.downloads[0]["estado"] == "concluido", timeout=20000)
    assert destino.exists() and destino.stat().st_size > 100


def test_salvar_pdf(win, qtbot, server, home):
    url, _ = server
    load(qtbot, win, url + "/")
    destino = home / "downloads" / "pagina.pdf"
    with qtbot.waitSignal(win.current_tab().page.pdfPrintingFinished, timeout=20000):
        win.save_pdf_to(str(destino))
    assert destino.exists() and destino.read_bytes()[:4] == b"%PDF"


def test_bloqueador_de_anuncios(win, qtbot, server):
    url, _ = server
    antes = win.ad_interceptor.count
    load(qtbot, win, url + "/com-anuncio")
    qtbot.waitUntil(lambda: win.ad_interceptor.count >= antes + 2, timeout=10000)


# --- Sessão de foco ---------------------------------------------------------------
def test_distracao_ganha_pausa(win, qtbot, server):
    url, _ = server
    win._begin_session("Teste", 25, [])
    win.current_tab().view.setUrl(QUrl(url + "/outra"))
    qtbot.waitUntil(title_is(win, "Uma pausa"), timeout=10000)
    assert win.session.blocked


def test_so_estes_sites(win, qtbot, server):
    url, port = server
    win._begin_session("Teste", 25, ["localhost"])
    tab = load(qtbot, win, f"http://localhost:{port}/")
    qtbot.waitUntil(lambda: tab.title() == "Inicio", timeout=10000)
    tab.view.setUrl(QUrl(url + "/outra"))  # 127.0.0.1 não está na lista
    qtbot.waitUntil(title_is(win, "Uma pausa"), timeout=10000)


def test_enter_valida_e_entra(win, qtbot):
    win.start_session()
    assert win.enter_screen.isVisible()
    win.enter_screen.edit.setText("Escrever")
    win.enter_screen.mode_only.setChecked(True)
    win.enter_screen._submit()
    assert win.enter_screen.error.text()  # falta o site
    win.enter_screen.sites.setText("docs.google.com, https://github.com/x")
    win.enter_screen._submit()
    assert win.session is not None
    assert win.session.only_sites == ["docs.google.com", "github.com"]


def test_reflect_pausa_e_intencoes(win, qtbot, home):
    win._begin_session("Estudar inglês", 25, [])
    win.end_session()
    assert win.reflect_screen.isVisible()
    win.reflect_screen.finish("sim", pause=True)
    assert win.break_view is not None and win.break_view.isVisible()
    sessoes = json.loads((home / "dados" / "sessoes.json").read_text(encoding="utf-8"))
    assert sessoes[-1]["avaliacao"] == "sim"
    win.end_break()
    assert not win.break_view.isVisible()
    assert win.store.recent_intentions()[0]["intencao"] == "Estudar inglês"
    win.handle_action(win.current_tab().page, QUrl("https://modo.local/acao/retomar?i=0"))
    assert win.session is not None and win.session.intention == "Estudar inglês"


def test_semana(win, qtbot):
    win._begin_session("Ler", 25, [])
    win.end_session()
    win.reflect_screen.finish("em_parte")
    win.show_week()
    qtbot.waitUntil(title_is(win, "Sua semana"), timeout=10000)


# --- Primeiro uso, novidades, coala e atualização ---------------------------
def _nova_janela(qtbot):
    from modo.window import MainWindow
    w = MainWindow()
    w.show()
    return w


def test_boas_vindas_no_primeiro_uso(qtbot, home):
    (home / "dados" / "estado.json").unlink()
    w = _nova_janela(qtbot)
    qtbot.waitUntil(title_is(w, "Bem-vindo ao MODO"), timeout=15000)
    close_window(qtbot, w)


def test_novidades_depois_de_atualizar(qtbot, home):
    (home / "dados" / "estado.json").write_text(json.dumps({"versao_vista": "0.1.2", "ultima_verificacao": 1}))
    w = _nova_janela(qtbot)
    qtbot.waitUntil(title_is(w, "Novidades do MODO"), timeout=15000)
    close_window(qtbot, w)


def test_coala(win):
    win.show_koala()
    assert win.koala.isVisible()
    win._escape()
    assert not win.koala.isVisible()


def test_aviso_de_atualizacao(win):
    win._on_update_available("9.9.9", False)
    assert win.update_banner.isVisible()
    assert "9.9.9" in win.update_banner.label.text()
