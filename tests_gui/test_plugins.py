"""Plugins do MODO e extensões do Chrome, com o app aberto de verdade."""

import json

from conftest import load


def _js(qtbot, tab, code):
    """Roda JavaScript na página (mundo principal) e devolve o resultado."""
    with qtbot.waitCallback(timeout=5000) as cb:
        tab.page.runJavaScript(code, 0, cb)
    return cb.args[0]


def _plugin(win, pasta, **data):
    folder = win.plugins_dir / pasta
    folder.mkdir(parents=True, exist_ok=True)
    for name, content in data.pop("_files", {}).items():
        (folder / name).write_text(content, encoding="utf-8")
    (folder / "plugin.json").write_text(json.dumps(data), encoding="utf-8")
    win.reload_plugins()
    win.set_plugin_active(pasta, True)


def test_plugin_roda_script_e_estilo(win, qtbot, server):
    url, _ = server
    _plugin(win, "marca", nome="Marca", sites=["127.0.0.1"], script="s.js", estilo="e.css",
            _files={"s.js": "document.body.dataset.plugin = 'ok';", "e.css": "h1 { color: rgb(1, 2, 3); }"})
    tab = load(qtbot, win, url + "/")
    qtbot.waitUntil(lambda: _js(qtbot, tab, "document.body.dataset.plugin") == "ok", timeout=10000)
    assert _js(qtbot, tab, "getComputedStyle(document.querySelector('h1')).color") == "rgb(1, 2, 3)"
    # o site não enxerga as variáveis do plugin (mundo isolado)
    assert _js(qtbot, tab, "typeof window.__modoPlugins") == "undefined"


def test_plugin_so_durante_o_foco(win, qtbot, server):
    url, _ = server
    _plugin(win, "foco", nome="Foco", sites=["*"], quando="em_sessao",
            script="s.js", _files={"s.js": "document.body.dataset.foco = 'sim';"})
    tab = load(qtbot, win, url + "/")
    qtbot.wait(300)
    assert _js(qtbot, tab, "document.body.dataset.foco || ''") == ""
    win._begin_session("Teste", 25, ["127.0.0.1"])  # ao entrar no foco, roda nas abas abertas
    qtbot.waitUntil(lambda: _js(qtbot, tab, "document.body.dataset.foco || ''") == "sim", timeout=10000)


def test_comandos_e_eventos(win, qtbot, server):
    url, _ = server
    _plugin(win, "cmd", nome="Cmd", comandos=[{"nome": "Abrir outra", "abrir": url + "/outra"}],
            eventos={"entrar_foco": {"mensagem": "Bom foco, do plugin."}})
    entry = next(e for e in win._palette_entries("abrir outra") if e[0] == "Abrir outra")
    assert entry[1] == "Cmd"
    entry[2]()
    qtbot.waitUntil(lambda: win.current_tab().title() == "Outra", timeout=10000)
    win._begin_session("Teste", 25, [])
    assert "Bom foco, do plugin." in win.toast.text()


def test_exemplos_e_tela_de_plugins(win, qtbot):
    win.show_plugins()
    qtbot.waitUntil(lambda: win.current_tab().title() == "Plugins e extensões", timeout=10000)
    from PyQt6.QtCore import QUrl
    win.handle_action(win.current_tab().page, QUrl("https://modo.local/acao/exemplo?id=sem-distracoes-youtube"))
    assert (win.plugins_dir / "sem-distracoes-youtube" / "plugin.json").exists()
    assert "sem-distracoes-youtube" in win.store.config["plugins_ativos"]
    win.handle_action(win.current_tab().page, QUrl("https://modo.local/acao/plugin?op=desativar&id=sem-distracoes-youtube"))
    assert "sem-distracoes-youtube" not in win.store.config["plugins_ativos"]
    win.handle_action(win.current_tab().page, QUrl("https://modo.local/acao/plugin?op=remover&id=sem-distracoes-youtube"))
    assert not (win.plugins_dir / "sem-distracoes-youtube").exists()


def test_extensao_do_chrome(win, qtbot, server, home):
    if win.ext_manager is None:
        import pytest
        pytest.skip("Qt sem suporte a extensões")
    url, _ = server
    ext = home / "extensao"
    ext.mkdir()
    (ext / "manifest.json").write_text(json.dumps({
        "manifest_version": 3, "name": "Marcador de teste", "version": "1.0", "description": "Teste do MODO",
        "content_scripts": [{"matches": ["<all_urls>"], "js": ["marca.js"], "run_at": "document_end"}],
    }), encoding="utf-8")
    (ext / "marca.js").write_text("document.documentElement.dataset.extensao = 'rodou';", encoding="utf-8")
    assert win.install_extension_file(str(ext), confirm=False)
    qtbot.waitUntil(lambda: any(e.name() == "Marcador de teste" and e.isEnabled() for e in win.installed_extensions()),
                    timeout=15000)
    tab = load(qtbot, win, url + "/outra")
    qtbot.waitUntil(lambda: _js(qtbot, tab, "document.documentElement.dataset.extensao || ''") == "rodou",
                    timeout=10000)
    info = next(e for e in win.installed_extensions() if e.name() == "Marcador de teste")
    win.remove_extension(info.id())
    qtbot.waitUntil(lambda: not any(e.name() == "Marcador de teste" for e in win.installed_extensions()), timeout=15000)
