"""Apresentação, sugestões, favoritos e senhas, com o app aberto."""

import json

from PyQt6.QtWidgets import QApplication

from conftest import load


def _js(qtbot, tab, code):
    with qtbot.waitCallback(timeout=5000) as cb:
        tab.page.runJavaScript(code, 0, cb)
    return cb.args[0]


def test_apresentacao(win, qtbot):
    win.show_tour()
    tab = win.current_tab()
    qtbot.waitUntil(lambda: tab.title() == "Bem-vindo ao MODO", timeout=10000)
    assert _js(qtbot, tab, "document.body.dataset.passo") == "1"
    _js(qtbot, tab, "document.getElementById('next').click()")
    assert _js(qtbot, tab, "document.body.dataset.passo") == "2"
    assert any(e[0] == "Ver a apresentação" for e in win._palette_entries("apresenta"))


def test_enviar_sugestao_copia_com_versao(win, qtbot):
    from modo import __version__
    win.show_feedback()
    tab = win.current_tab()
    qtbot.waitUntil(lambda: tab.title() == "Enviar sugestão", timeout=10000)
    # o envio do formulário passa pela ação interna, como um clique em "Copiar texto"
    _js(qtbot, tab, """document.querySelector('textarea').value = 'Achei a pausa ótima + útil';
                       document.querySelector('button[value=copiar]').click()""")
    qtbot.waitUntil(lambda: "Achei a pausa ótima + útil" in QApplication.clipboard().text(), timeout=10000)
    text = QApplication.clipboard().text()
    assert text.startswith("[Problema] Achei a pausa")
    assert f"MODO {__version__}" in text


def test_site_comum_nao_aciona_comandos(win, qtbot, server):
    url, _ = server
    tab = load(qtbot, win, url + "/ataque")
    _js(qtbot, tab, "document.getElementById('a').click()")
    qtbot.wait(800)
    assert not (win.plugins_dir / "lembrete-de-agua").exists()


def test_trazer_favoritos_do_chrome(win, qtbot, home, monkeypatch):
    chrome = home / "xdg" / "google-chrome" / "Default"
    chrome.mkdir(parents=True)
    (chrome / "Bookmarks").write_text(json.dumps({"roots": {"bookmark_bar": {"type": "folder", "children": [
        {"type": "url", "name": "Dicionário", "url": "https://www.dicio.com.br/"}]}}}), encoding="utf-8")
    monkeypatch.setenv("XDG_CONFIG_HOME", str(home / "xdg"))
    assert win.import_favorites(str(home / "outro" / "Bookmarks")) == 0  # só arquivos que o MODO achou
    assert win.import_favorites(str(chrome / "Bookmarks")) == 1
    entry = next(e for e in win._palette_entries("dicion") if e[0].startswith("Favorito:"))
    assert entry[0] == "Favorito: Dicionário"
    win.show_import()
    qtbot.waitUntil(lambda: win.current_tab().title() == "Trazer do Chrome", timeout=10000)


def test_importar_senhas_e_preencher(win, qtbot, server, home, monkeypatch):
    from modo.cofre import Vault
    url, _ = server
    monkeypatch.setenv("MODO_COFRE", "memoria")
    win.vault = Vault(win.store.dir)
    csv = home / "senhas.csv"
    csv.write_text(f"name,url,username,password\nlocal,{url}/login,joao@ex.com,segredo\n", encoding="utf-8")
    assert win.import_passwords_file(str(csv), ask=False) == 1
    assert "segredo" not in (win.store.dir / "senhas.json").read_text()
    tab = load(qtbot, win, url + "/login")
    qtbot.waitUntil(lambda: "Ctrl+Shift+L" in win.toast.text(), timeout=5000)
    win.fill_password()
    qtbot.waitUntil(lambda: _js(qtbot, tab, "document.querySelector('[name=senha]').value") == "segredo",
                    timeout=5000)
    assert _js(qtbot, tab, "document.querySelector('[name=email]').value") == "joao@ex.com"
