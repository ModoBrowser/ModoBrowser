"""Base dos testes de interface: abre o MODO de verdade numa tela virtual.

Roda no GitHub Actions com xvfb (veja .github/workflows/testes.yml). Cada teste
recebe uma janela nova, uma pasta de dados vazia e um pequeno servidor web local.
"""

import json
import os
import sys
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

os.environ.setdefault("QTWEBENGINE_DISABLE_SANDBOX", "1")
os.environ.setdefault("QTWEBENGINE_CHROMIUM_FLAGS", "--no-sandbox --disable-gpu --disable-dev-shm-usage")

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest  # noqa: E402
from PyQt6 import QtWebEngineWidgets  # noqa: E402,F401  (precisa vir antes de criar a QApplication)

PAGES = {
    "/": ("text/html", "<html><head><title>Inicio</title></head><body><h1>Pagina local</h1>"
                       "<p>foco foco foco</p><a id='baixar' href='/arquivo.txt'>baixar</a></body></html>"),
    "/outra": ("text/html", "<html><head><title>Outra</title></head><body>outra pagina</body></html>"),
    "/anuncio.js": ("application/javascript", "window.anuncio = true;"),
    "/com-anuncio": ("text/html", "<html><head><title>Com anuncio</title>"
                                  "<script src='https://securepubads.doubleclick.net/tag/js/gpt.js'></script>"
                                  "<script src='https://www.googletagmanager.com/gtag/js'></script>"
                                  "</head><body>texto</body></html>"),
}


def _png(size: int = 16) -> bytes:
    """PNG válido de um quadrado vermelho, para testar o ícone do site."""
    import struct
    import zlib

    def chunk(kind: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)

    rows = b"".join(b"\x00" + b"\xb8\x43\x2f\xff" * size for _ in range(size))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b""))


_PNG = _png()

PAGES["/com-icone"] = ("text/html", "<html><head><title>Com icone</title>"
                                     "<link rel='icon' href='/icone.png'></head><body>oi</body></html>")
PAGES["/artigo"] = ("text/html", "<html><head><title>Artigo</title></head><body><article><h1>Longo</h1>"
                                  + "".join("<p>" + "Texto corrido sobre foco e atencao. " * 14 + "</p>" for _ in range(9))
                                  + "</article></body></html>")

PAGES["/login"] = ("text/html", "<html><head><title>Entrar</title></head><body><form>"
                                "<input type='email' name='email'><input type='password' name='senha'>"
                                "<button>Entrar</button></form></body></html>")
PAGES["/ataque"] = ("text/html", "<html><head><title>Ataque</title></head><body>"
                                 "<a id='a' href='https://modo.local/acao/exemplo?id=lembrete-de-agua'>x</a></body></html>")


class _Handler(BaseHTTPRequestHandler):
    def do_GET(self):  # noqa: N802
        if self.path == "/icone.png":
            self.send_response(200)
            self.send_header("Content-Type", "image/png")
            self.send_header("Content-Length", str(len(_PNG)))
            self.end_headers()
            self.wfile.write(_PNG)
            return
        if self.path.startswith("/sugestoes"):
            body = json.dumps(["foco", ["foco total", "foco no trabalho"]]).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        if self.path == "/arquivo.txt":
            body = b"conteudo do MODO\n" * 64
            self.send_response(200)
            self.send_header("Content-Type", "application/octet-stream")
            self.send_header("Content-Disposition", 'attachment; filename="arquivo.txt"')
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        kind, text = PAGES.get(self.path.split("?")[0], ("text/html", "<title>404</title>nada"))
        body = text.encode()
        self.send_response(200)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


@pytest.fixture(scope="session")
def server():
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{httpd.server_port}", httpd.server_port
    httpd.shutdown()


@pytest.fixture
def home(monkeypatch):
    with tempfile.TemporaryDirectory() as d:
        base = Path(d)
        (base / "dados").mkdir()
        (base / "downloads").mkdir()
        config = {
            "verificar_atualizacoes": False,
            "pasta_downloads": str(base / "downloads"),
            "distracoes": ["127.0.0.1"],
        }
        (base / "dados" / "config.json").write_text(json.dumps(config), encoding="utf-8")
        from modo import __version__
        # Sem boas-vindas nem novidades: a primeira aba abre direto na nova aba.
        (base / "dados" / "estado.json").write_text(json.dumps({"versao_vista": __version__}), encoding="utf-8")
        monkeypatch.setenv("MODO_HOME", str(base / "dados"))
        yield base


@pytest.fixture
def win(qtbot, home):
    from modo.window import MainWindow

    w = MainWindow()  # apaga-se sozinha ao fechar (WA_DeleteOnClose), então não vai para o qtbot.addWidget
    w.resize(1200, 800)
    w.show()
    qtbot.waitExposed(w)
    qtbot.waitUntil(lambda: w.current_tab() is not None and w.current_tab().title() != "", timeout=15000)
    yield w
    close_window(qtbot, w)


def close_window(qtbot, w):
    from PyQt6 import sip

    if not sip.isdeleted(w):
        w.close()
    qtbot.wait(50)


def load(qtbot, win, url, timeout=15000):
    """Abre um endereço na aba atual e espera terminar de carregar."""
    from PyQt6.QtCore import QUrl

    tab = win.current_tab()
    with qtbot.waitSignal(tab.page.loadFinished, timeout=timeout):
        tab.view.setUrl(QUrl(url))
    return tab
