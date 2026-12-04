"""Recursos da v0.3.0: navegador mais fluido."""

import json
import time

from PyQt6.QtCore import QPoint, QPointF, Qt
from PyQt6.QtGui import QMouseEvent, QWheelEvent
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication

from conftest import close_window, load


def _estado(home, **values):
    path = home / "dados" / "estado.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    data.update(values)
    path.write_text(json.dumps(data), encoding="utf-8")


def _janela(qtbot):
    from modo.window import MainWindow
    w = MainWindow()
    w.resize(1200, 800)
    w.show()
    qtbot.waitExposed(w)
    return w


# --- Ritmo -------------------------------------------------------------------
def test_restaura_abas_e_so_carrega_ao_abrir(qtbot, home, server):
    url, _ = server
    _estado(home, abas=[{"url": url + "/", "titulo": "Inicio"}, {"url": url + "/outra", "titulo": "Outra", "zoom": 1.2}],
            aba_atual=0)
    w = _janela(qtbot)
    assert len(w.tabs) == 2
    qtbot.waitUntil(lambda: w.current_tab().page.title() == "Inicio", timeout=15000)
    second = w.tabs[1]
    assert second.pending_url and second.title() == "Outra"  # ainda não carregou
    w.switch_to(second)
    qtbot.waitUntil(lambda: second.page.title() == "Outra", timeout=15000)
    assert abs(second.view.zoomFactor() - 1.2) < 0.01
    close_window(qtbot, w)


def test_salva_abas_ao_fechar(win, qtbot, server, home):
    url, _ = server
    load(qtbot, win, url + "/outra")
    close_window(qtbot, win)
    data = json.loads((home / "dados" / "estado.json").read_text(encoding="utf-8"))
    assert data["abas"][0]["url"].endswith("/outra")


def test_botao_voltar_do_mouse(win, qtbot, server):
    url, _ = server
    load(qtbot, win, url + "/")
    tab = load(qtbot, win, url + "/outra")
    target = tab.view.focusProxy() or tab.view
    pos = QPointF(20, 20)
    ev = QMouseEvent(QMouseEvent.Type.MouseButtonPress, pos, target.mapToGlobal(pos),
                     Qt.MouseButton.BackButton, Qt.MouseButton.BackButton, Qt.KeyboardModifier.NoModifier)
    QApplication.sendEvent(target, ev)
    qtbot.waitUntil(lambda: tab.page.url().toString().endswith("/"), timeout=10000)


def test_deslizar_no_touchpad_volta(win, qtbot, server):
    url, _ = server
    load(qtbot, win, url + "/")
    tab = load(qtbot, win, url + "/outra")
    target = tab.view.focusProxy() or tab.view
    for _ in range(4):
        ev = QWheelEvent(QPointF(30, 30), QPointF(target.mapToGlobal(QPoint(30, 30))), QPoint(120, 0), QPoint(120, 0),
                         Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier, Qt.ScrollPhase.ScrollUpdate, False)
        QApplication.sendEvent(target, ev)
    qtbot.waitUntil(lambda: tab.page.url().toString().endswith("/"), timeout=10000)


def test_icone_do_site(win, qtbot, server):
    url, _ = server
    tab = load(qtbot, win, url + "/com-icone")
    qtbot.waitUntil(lambda: tab.icon is not None, timeout=10000)


def test_ctrl_tab_por_ordem_de_uso(win):
    a = win.current_tab()
    b = win.new_tab()
    c = win.new_tab()
    win.switch_to(a)
    win.switch_to(c)
    win.switch_recent()
    assert win.current_tab() is a
    assert b in win.tabs


def test_abas_dormem_e_acordam(win, qtbot, server):
    url, _ = server
    first = load(qtbot, win, url + "/outra")
    win.new_tab()
    qtbot.waitUntil(lambda: win.sleep_tab(first) or first.is_sleeping(), timeout=15000)
    assert first.is_sleeping()
    win.switch_to(first)
    qtbot.waitUntil(lambda: not first.is_sleeping(), timeout=10000)


def test_previa_da_aba(win, qtbot, server):
    url, _ = server
    first = load(qtbot, win, url + "/")
    win.new_tab()
    assert first.preview is not None and not first.preview.isNull()


# --- Barra de comandos -----------------------------------------------------------
def test_completa_enquanto_digita(win, qtbot):
    for u in ["https://github.com/a", "https://github.com/b"]:
        win.store.add_history(u, u)
    win.palette.open()
    QTest.keyClicks(win.palette.edit, "git")
    assert win.palette.edit.text() == "github.com"
    assert win.palette.edit.selectedText() == "hub.com"
    QTest.keyClick(win.palette.edit, Qt.Key.Key_Tab)
    assert not win.palette.edit.hasSelectedText()


def test_calculadora_e_atalhos(win):
    assert win._palette_entries("15% de 230")[0][0] == "= 34,5"
    first = win._palette_entries("w foco")[0]
    assert first[0] == "Abrir “w foco”" and "wikipedia" in first[1]


def test_sugestoes_de_busca(win, qtbot, server):
    url, _ = server
    win.store.config["sugestoes_busca"] = True
    win.store.config["sugestoes_url"] = url + "/sugestoes?q="
    win._palette_entries("foco")
    qtbot.waitUntil(lambda: win._suggestions.get("foco") == ["foco total", "foco no trabalho"], timeout=10000)
    labels = [e[0] for e in win._palette_entries("foco")]
    assert "Buscar: foco total" in labels


def test_carrega_antes_do_clique(win, qtbot, server):
    url, _ = server
    target = url + "/outra"
    win.preload_hint(target)
    qtbot.waitUntil(lambda: win._preload_page is not None and win._preload_page.title() == "Outra", timeout=15000)
    preloaded = win._preload_page
    win.open_text(target)
    assert win.current_tab().page is preloaded
    qtbot.waitUntil(lambda: win.current_tab().title() == "Outra", timeout=5000)


# --- Movimento ----------------------------------------------------------------------
def test_tela_dividida(win, qtbot, server):
    url, _ = server
    a = load(qtbot, win, url + "/")
    b = win.new_tab(url + "/outra")
    win.switch_to(a)
    win.open_split()
    assert win.split_tab is b and win.split_holder.isVisible() and b.place == "split"
    win.switch_to(b)  # troca os lados
    assert win.current_tab() is b and win.split_tab is a
    win.close_split()
    assert win.split_tab is None and not win.split_holder.isVisible()


def test_janela_flutuante(win, qtbot, server):
    url, _ = server
    tab = load(qtbot, win, url + "/outra")
    win.toggle_float()
    assert tab.place == "float" and tab in win.floats and win.floats[tab].isVisible()
    assert win.current_tab() is not tab
    win.toggle_float()
    qtbot.waitUntil(lambda: tab.place == "stack", timeout=5000)
    assert not win.floats


def test_lateral_desliza(win, qtbot):
    win._show_sidebar()
    assert win.sidebar.isVisible()
    qtbot.waitUntil(lambda: win.sidebar.pos().x() == 0, timeout=2000)


# --- Foco que flui --------------------------------------------------------------------------
def test_retoma_sessao_interrompida(qtbot, home):
    _estado(home, sessao_ativa={"intencao": "Escrever", "inicio": time.time() - 300, "minutos": 25,
                                "sites": [], "tempo": {"docs.google.com": 120}, "bloqueios": {}, "anuncios": 3})
    w = _janela(qtbot)
    qtbot.waitUntil(lambda: w.resume_banner.isVisible(), timeout=5000)
    assert "Escrever" in w.resume_banner.label.text()
    w._resume_session()
    assert w.session is not None and w.session.intention == "Escrever"
    assert 19 * 60 < w.session.remaining() <= 20 * 60
    assert w.session.time_by_host["docs.google.com"] == 120
    close_window(qtbot, w)


def test_aviso_de_dois_minutos(win):
    win._begin_session("Ler", 25, [])
    win.session.started = time.time() - 25 * 60 + 100
    win._tick()
    assert win.session.warned
    assert "2 minutos" in win.toast.text()


def test_leitura_automatica_em_artigo(win, qtbot, server):
    url, _ = server
    win._begin_session("Estudar", 25, ["127.0.0.1"])
    load(qtbot, win, url + "/artigo")
    qtbot.waitUntil(lambda: "Modo leitura ativado" in win.toast.text(), timeout=10000)
