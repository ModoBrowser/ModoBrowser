"""Atualizador do MODO: confere no GitHub e, no Windows, baixa, confere e instala.

No Mac e no Linux o botão abre o download do instalador certo no navegador do
sistema. Toda a rede é assíncrona (QNetworkAccessManager): o app nunca trava.
"""

import json
import platform
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from PyQt6.QtCore import QObject, QUrl, pyqtSignal
from PyQt6.QtGui import QDesktopServices
from PyQt6.QtNetwork import QNetworkAccessManager, QNetworkReply, QNetworkRequest

from . import versoes as V


def _rosetta() -> bool:
    """True num Mac com chip M rodando a versão Intel do MODO."""
    if sys.platform != "darwin":
        return False
    try:
        out = subprocess.run(["sysctl", "-n", "sysctl.proc_translated"], capture_output=True, text=True, timeout=2)
        return out.stdout.strip() == "1"
    except (OSError, subprocess.SubprocessError):
        return False


class Updater(QObject):
    available = pyqtSignal(str, bool)  # versão nova, instala sozinho?
    uptodate = pyqtSignal()            # resposta a uma verificação pedida pela pessoa
    progress = pyqtSignal(int)         # 0–100 durante o download
    failed = pyqtSignal(str)           # mensagem para mostrar
    installing = pyqtSignal()          # instalador iniciado: o app deve fechar

    def __init__(self, store, current_version: str, parent=None):
        super().__init__(parent)
        self.store = store
        self.current = current_version
        self.net = QNetworkAccessManager(self)
        self.release: dict | None = None
        self.system = platform.system()
        self.asset = V.asset_name(self.system, platform.machine(), _rosetta())
        self.auto = V.can_auto_install(self.system, bool(getattr(sys, "frozen", False)))
        self._busy = False

    # Rede ---------------------------------------------------------------
    def _request(self, url: str, api: bool = False) -> QNetworkRequest:
        req = QNetworkRequest(QUrl(url))
        req.setRawHeader(b"User-Agent", f"MODO/{self.current}".encode())
        if api:
            req.setRawHeader(b"Accept", b"application/vnd.github+json")
        req.setAttribute(QNetworkRequest.Attribute.RedirectPolicyAttribute,
                         QNetworkRequest.RedirectPolicy.NoLessSafeRedirectPolicy)
        return req

    # Verificação ----------------------------------------------------------
    def check(self, force: bool = False) -> None:
        state = self.store.load_state()
        enabled = bool(self.store.config.get("verificar_atualizacoes", True))
        if self._busy or not V.should_check(float(state.get("ultima_verificacao", 0)), time.time(), enabled, force):
            return
        reply = self.net.get(self._request(V.API_LATEST, api=True))
        reply.finished.connect(lambda: self._on_latest(reply, force))

    def _on_latest(self, reply: QNetworkReply, force: bool) -> None:
        reply.deleteLater()
        if reply.error() != QNetworkReply.NetworkError.NoError:
            if force:
                self.failed.emit("Não consegui verificar agora. Confira sua internet e tente de novo.")
            return
        try:
            data = json.loads(bytes(reply.readAll()).decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            if force:
                self.failed.emit("O GitHub respondeu algo inesperado. Tente mais tarde.")
            return
        self.store.save_state(ultima_verificacao=time.time())
        tag = str(data.get("tag_name", ""))
        if tag and V.is_newer(tag, self.current):
            self.release = data
            self.available.emit(tag.lstrip("vV"), self.auto and bool(V.find_asset(data, V.SUMS_NAME)))
        elif force:
            self.uptodate.emit()

    # Atualização ----------------------------------------------------------
    def start(self) -> None:
        """Chamado pelo botão Atualizar/Baixar."""
        if self._busy or not self.release:
            return
        url = V.find_asset(self.release, self.asset)
        if not url and V.fallback_asset(self.asset):
            url = V.find_asset(self.release, V.fallback_asset(self.asset))
        sums_url = V.find_asset(self.release, V.SUMS_NAME)
        if not url:
            QDesktopServices.openUrl(QUrl(self.release.get("html_url") or V.RELEASES_PAGE))
            return
        if not (self.auto and sums_url):
            QDesktopServices.openUrl(QUrl(url))  # o navegador do sistema baixa o instalador
            return
        self._busy = True
        reply = self.net.get(self._request(sums_url))
        reply.finished.connect(lambda: self._on_sums(reply, url))

    def _fail(self, message: str) -> None:
        self._busy = False
        self.failed.emit(message)

    def _on_sums(self, reply: QNetworkReply, url: str) -> None:
        reply.deleteLater()
        if reply.error() != QNetworkReply.NetworkError.NoError:
            self._fail("Não consegui baixar a atualização. Tente de novo mais tarde.")
            return
        expected = V.parse_sums(bytes(reply.readAll()).decode("utf-8", "replace")).get(self.asset)
        if not expected:
            self._fail("Esta versão não tem impressão digital publicada. Baixe pelo site.")
            return
        folder = Path(tempfile.mkdtemp(prefix="modo-atualizacao-"))
        target = folder / self.asset
        handle = open(target, "wb")
        dl = self.net.get(self._request(url))
        dl.readyRead.connect(lambda: handle.write(bytes(dl.readAll())))
        dl.downloadProgress.connect(lambda got, total: total > 0 and self.progress.emit(int(got * 100 / total)))
        dl.finished.connect(lambda: self._on_download(dl, handle, target, expected))

    def _on_download(self, reply: QNetworkReply, handle, target: Path, expected: str) -> None:
        handle.write(bytes(reply.readAll()))
        handle.close()
        reply.deleteLater()
        if reply.error() != QNetworkReply.NetworkError.NoError:
            self._fail("O download foi interrompido. Tente de novo.")
            return
        if V.sha256_file(target) != expected:
            target.unlink(missing_ok=True)
            self._fail("O arquivo baixado não confere com o publicado. Nada foi instalado.")
            return
        try:
            # Instalação silenciosa: o Inno Setup fecha o MODO, troca os arquivos e o abre de novo.
            flags = getattr(subprocess, "DETACHED_PROCESS", 0) | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
            subprocess.Popen([str(target), "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/CLOSEAPPLICATIONS"],
                             creationflags=flags, close_fds=True)
        except OSError:
            self._fail("Não consegui iniciar o instalador. Baixe pelo site.")
            return
        self.installing.emit()
