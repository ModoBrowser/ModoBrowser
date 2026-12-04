"""Janela principal do MODO."""

import json
import platform
import shutil
import subprocess
import sys
import tempfile
import time
from datetime import datetime
from pathlib import Path

from PyQt6.QtCore import QEvent, QPoint, QRectF, QStandardPaths, QTimer, QUrl, QUrlQuery, Qt, qVersion
from PyQt6.QtGui import QCursor, QDesktopServices, QGuiApplication, QKeySequence, QPainterPath, QRegion, QShortcut
from PyQt6.QtNetwork import QNetworkAccessManager, QNetworkReply, QNetworkRequest
from PyQt6.QtWebEngineCore import (QWebEngineDownloadRequest, QWebEnginePage, QWebEngineProfile, QWebEngineScript,
                                   QWebEngineSettings, QWebEngineUrlRequestInterceptor)
from PyQt6.QtWebEngineWidgets import QWebEngineView
from PyQt6.QtWidgets import (
    QApplication, QFileDialog, QFrame, QHBoxLayout, QInputDialog, QLabel, QMainWindow, QMessageBox, QProgressBar, QSplitter,
    QStackedWidget, QToolButton, QVBoxLayout, QWidget,
)

from . import __version__
from .config import Store, create_profile, default_dir, list_profiles, private_dir, profile_name
from . import resumo as RS
from . import importar as IM
from .cofre import HAS_PASSWORD_FIELD_JS, Vault, fill_js
from .koala import FECHAR as FECHAR_COALA, FRASES as FRASES_COALA, koala_html
from . import adblock
from . import plugins as PL
from .novidades import notes_for
from .pages import (INTERNAL, block_html, breathe_html, favorites_html, feedback_html, highlights_html,
                    import_html, new_tab_html, news_html, plugins_html, week_html,
                    welcome_html)
from .semana import week_stats
from .calc import evaluate
from .reader import READER_AUTO_JS, READER_JS
from .session import FocusSession
from .util import fmt_clock, host_of, shortcut_url, to_url, unique_name
from .styles import PALETTES, build_style, pick_palette
from .updater import Updater
from .widgets import (ANIMATE, CommandPalette, EnterScreen, FindBar, ReflectScreen, Sidebar, Toast, UpdateBanner,
                      filter_entries, slide_in)

INTERNAL_HOST = "modo.local"

EXAMPLES_DIR = Path(__file__).resolve().parent / "plugins_exemplo"
APP_WORLD = QWebEngineScript.ScriptWorldId.ApplicationWorld  # o "mundo" isolado dos plugins


PERMISSION_NAMES = {
    "Geolocation": "sua localização",
    "MediaAudioCapture": "o microfone",
    "MediaVideoCapture": "a câmera",
    "MediaAudioVideoCapture": "a câmera e o microfone",
    "DesktopVideoCapture": "a captura de tela",
    "DesktopAudioVideoCapture": "a captura de tela com áudio",
    "ClipboardReadWrite": "a área de transferência",
}


# ---------------------------------------------------------------------------
# Página: intercepta navegação para bloquear distrações e tratar ações internas
# ---------------------------------------------------------------------------
class ModoPage(QWebEnginePage):
    def __init__(self, profile: QWebEngineProfile, win: "MainWindow", parent=None):
        super().__init__(profile, parent)
        self.win = win
        self.last_good_url: QUrl | None = None

    def acceptNavigationRequest(self, url: QUrl, nav_type, is_main_frame: bool) -> bool:
        if url.host() == INTERNAL_HOST and url.path().startswith("/acao/"):
            if self.url().host() != INTERNAL_HOST:
                return False  # um site comum não pode acionar comandos do MODO
            target = QUrl(url)
            QTimer.singleShot(0, lambda: self.win.handle_action(self, target))
            return False
        if is_main_frame and url.scheme() in ("http", "https"):
            host = host_of(url.toString())
            if self.win.should_block(host):
                target = url.toString()
                QTimer.singleShot(0, lambda: self.win.show_block(self, host, target))
                return False
        return super().acceptNavigationRequest(url, nav_type, is_main_frame)

    def createWindow(self, window_type):
        return self.win.create_window_page(window_type)


class _LinkCatcher(QWebEnginePage):
    """Recebe links abertos em 'nova aba' quando o limite foi atingido e os guarda."""

    def __init__(self, profile: QWebEngineProfile, win: "MainWindow"):
        super().__init__(profile, win)
        self.win = win

    def acceptNavigationRequest(self, url: QUrl, nav_type, is_main_frame: bool) -> bool:
        if url.scheme() in ("http", "https"):
            link = url.toString()
            QTimer.singleShot(0, lambda: self.win.limit_reached_save(link))
            QTimer.singleShot(0, self.deleteLater)
        return False


class _KoalaPage(QWebEnginePage):
    """Página do easter egg: um clique em qualquer lugar fecha o coala."""

    def __init__(self, profile: QWebEngineProfile, on_close, parent=None):
        super().__init__(profile, parent)
        self.on_close = on_close

    def acceptNavigationRequest(self, url: QUrl, nav_type, is_main_frame: bool) -> bool:
        if url.toString() == FECHAR_COALA:
            QTimer.singleShot(0, self.on_close)
            return False
        return super().acceptNavigationRequest(url, nav_type, is_main_frame)


_PROFILES: dict[str, QWebEngineProfile] = {}
_WINDOWS: set = set()  # janelas abertas (perfis e privadas), para o Python não descartá-las
MARK_COLOR = "rgba(232, 190, 80, .45)"


def _profile_for(store: Store) -> QWebEngineProfile:
    """Um perfil (cookies, logins, cache) por pasta de dados, reaproveitado entre janelas.

    O Chromium não aceita dois perfis abertos com o mesmo nome. A pasta padrão
    (~/.modo) mantém o nome "modo" para não perder os logins de quem já usa.
    """
    import hashlib
    name = "modo" if store.dir.resolve() == default_dir().resolve() else \
        "modo-" + hashlib.sha1(str(store.dir.resolve()).encode()).hexdigest()[:10]
    if name not in _PROFILES:
        # O perfil pertence ao aplicativo, para ser destruído depois das páginas.
        _PROFILES[name] = QWebEngineProfile(name, QApplication.instance())
    return _PROFILES[name]


class AdInterceptor(QWebEngineUrlRequestInterceptor):
    """Bloqueia anúncios e rastreadores de terceiros (veja modo/adblock.py)."""

    def __init__(self, win: "MainWindow"):
        super().__init__(win)
        self.win = win
        self.count = 0

    def interceptRequest(self, info) -> None:  # roda fora da thread da interface: só contas simples aqui
        config = self.win.store.config
        if not config.get("bloquear_anuncios", True):
            return
        if adblock.should_block(info.requestUrl().host(), info.firstPartyUrl().host(),
                                config.get("bloqueio_excecoes", [])):
            info.block(True)
            self.count += 1
            session = self.win.session
            if session is not None:
                session.ads_blocked += 1


class _OverlayPage(QWebEnginePage):
    """Página de uma tela sobreposta (pausa): links modo.local/acao/<nome> chamam funções."""

    def __init__(self, profile: QWebEngineProfile, actions: dict, parent=None):
        super().__init__(profile, parent)
        self.actions = actions

    def acceptNavigationRequest(self, url: QUrl, nav_type, is_main_frame: bool) -> bool:
        if url.host() == INTERNAL_HOST and url.path().startswith("/acao/"):
            fn = self.actions.get(url.path().rsplit("/", 1)[-1])
            if fn:
                QTimer.singleShot(0, fn)
            return False
        return super().acceptNavigationRequest(url, nav_type, is_main_frame)


class Tab:
    def __init__(self, view: QWebEngineView, page: ModoPage):
        self.view = view
        self.page = page
        self.last_active = time.time()
        self.pending_url: str | None = None    # aba restaurada que ainda não carregou
        self.pending_title = ""
        self.icon = None                        # ícone do site (QIcon)
        self.preview = None                     # miniatura (QPixmap) para a prévia na lateral
        self.place = "stack"                    # stack, split (lado direito) ou float (janela flutuante)

    def title(self) -> str:
        if self.pending_url:
            return self.pending_title or self.pending_url
        return self.page.title() or self.page.url().toString() or "Nova aba"

    def url_text(self) -> str:
        return self.pending_url or ("" if self.is_internal() else self.page.url().toString())

    def is_internal(self) -> bool:
        if self.pending_url:
            return False
        url = self.page.url()
        return url.host() == INTERNAL_HOST or url.scheme() in ("data", "about", "")

    def is_sleeping(self) -> bool:
        return bool(self.pending_url) or self.page.lifecycleState() != QWebEnginePage.LifecycleState.Active


class FloatWindow(QWidget):
    """Janela pequena e sempre por cima com uma aba dentro (vídeo flutuante)."""

    def __init__(self, win: "MainWindow", tab: Tab):
        super().__init__(None, Qt.WindowType.Window | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.Tool)
        self.win, self.tab = win, tab
        self.setWindowTitle(f"{tab.title()} · MODO")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(tab.view)
        self.resize(480, 300)

    def closeEvent(self, event) -> None:
        self.win._unfloat(self.tab)
        super().closeEvent(event)


# ---------------------------------------------------------------------------
# Janela
# ---------------------------------------------------------------------------
class MainWindow(QMainWindow):
    def __init__(self, start_url: str | None = None, store_dir=None, private: bool = False):
        super().__init__()
        self.private = private
        if private:
            store_dir = private_dir(store_dir)
        self.store = Store(store_dir) if store_dir else Store()
        self.profile_name = "" if private else profile_name(self.store.dir)
        self.setWindowTitle(self._title_suffix())
        _WINDOWS.add(self)
        self.session: FocusSession | None = None
        self.tabs: list[Tab] = []
        self.closed_tabs: list[tuple[str, str]] = []  # para Ctrl+Shift+T
        self.mru: list[Tab] = []                     # abas pela ordem de uso (Ctrl+Tab)
        self.split_tab: Tab | None = None            # aba no lado direito da tela dividida
        self.floats: dict[Tab, FloatWindow] = {}
        self._swipe = 0.0                            # gesto de deslizar no touchpad
        self._swipe_timer = QTimer(singleShot=True, interval=350)
        self._swipe_timer.timeout.connect(lambda: setattr(self, "_swipe", 0.0))
        self._preload_page: ModoPage | None = None   # página carregando antes do clique
        self._preload_url = ""
        self._preload_timer = QTimer(singleShot=True, interval=300)
        self._preload_timer.timeout.connect(self._do_preload)
        self._preload_wanted = ""
        self._suggestions: dict[str, list[str]] = {}
        self.plugins_dir = self.store.dir / "plugins"
        self.plugins: list[PL.Plugin] = PL.load_plugins(self.plugins_dir)
        self._popups: list[QWebEngineView] = []
        self.downloads: list[dict] = []
        self.sidebar_pinned = False
        self.theme = ""
        self._pending_summary: dict | None = None  # sessão encerrada aguardando o Reflect
        self.apply_theme()

        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        if private:
            # Sem nome = "fora do registro": cookies e cache só na memória, somem ao fechar.
            self.profile = QWebEngineProfile(QApplication.instance())
        else:
            self.profile = _profile_for(self.store)
        try:
            self.profile.setNotificationPresenter(self._present_notification)
        except AttributeError:
            pass
        self.ad_interceptor = AdInterceptor(self)
        self.profile.setUrlRequestInterceptor(self.ad_interceptor)
        self.profile.downloadRequested.connect(self._on_download)
        # Extensões do Chrome (Qt 6.10 ou mais novo)
        self.ext_manager = (self.profile.extensionManager()
                            if hasattr(self.profile, "extensionManager") and not private else None)
        if self.ext_manager is not None:
            self.ext_manager.installFinished.connect(self._on_extension_installed)
            self.ext_manager.uninstallFinished.connect(self._on_extension_changed)
        settings = self.profile.settings()
        for attr in ("ScrollAnimatorEnabled", "DnsPrefetchEnabled"):
            if hasattr(QWebEngineSettings.WebAttribute, attr):
                settings.setAttribute(getattr(QWebEngineSettings.WebAttribute, attr), True)

        # Layout: [barra de foco] [carregamento] [páginas], com sobreposições por cima
        self.container = QWidget(objectName="container")
        self.setCentralWidget(self.container)
        col = QVBoxLayout(self.container)
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(0)

        self.focus_bar = QFrame(objectName="focusBar")
        self.focus_bar.setFixedHeight(30)
        bar = QHBoxLayout(self.focus_bar)
        bar.setContentsMargins(12, 0, 8, 0)
        self.focus_label = QLabel(objectName="focusLabel")
        end_btn = QToolButton(text="Sair do modo foco", objectName="focusEnd")
        end_btn.clicked.connect(lambda: self.end_session())
        bar.addStretch()
        bar.addWidget(self.focus_label)
        bar.addStretch()
        bar.addWidget(end_btn)
        self.focus_bar.hide()

        # Linha fina que avança conforme a sessão passa
        self.session_progress = QProgressBar(objectName="sessionProgress", textVisible=False)
        self.session_progress.setRange(0, 1000)
        self.session_progress.setFixedHeight(2)
        self.session_progress.hide()

        self.loading = QProgressBar(objectName="loading", textVisible=False)
        self.loading.setFixedHeight(2)
        self.loading.hide()

        self.stack = QStackedWidget()
        # Tela dividida: a pilha de abas à esquerda e, quando dividida, uma aba à direita.
        self.splitter = QSplitter(Qt.Orientation.Horizontal)
        self.splitter.setChildrenCollapsible(False)
        self.splitter.setHandleWidth(6)
        self.split_holder = QStackedWidget()
        self.splitter.addWidget(self.stack)
        self.splitter.addWidget(self.split_holder)
        self.split_holder.hide()
        col.addWidget(self.focus_bar)
        col.addWidget(self.session_progress)
        col.addWidget(self.loading)
        col.addWidget(self.splitter, 1)

        self.sidebar = Sidebar(self.container, self)
        ANIMATE["on"] = bool(self.store.config.get("animacoes", True))
        self.palette = CommandPalette(self.container, self._palette_entries,
                                      completer=self.store.complete_host, on_highlight=self.preload_hint)
        self._net = QNetworkAccessManager(self)
        self._suggest_timer = QTimer(self, singleShot=True, interval=180, timeout=self._fetch_suggestions)
        self._suggest_text = ""
        self.find_bar = FindBar(self.container, self._find, self.close_find)
        self.break_view: QWebEngineView | None = None  # pausa com respiração, criada na primeira vez
        self._break_timer = QTimer(self, singleShot=True, timeout=self._break_done)
        self.enter_screen = EnterScreen(self.container, self._begin_session, self._focus_page)
        self.reflect_screen = ReflectScreen(self.container, self._finish_reflect)
        for screen in (self.enter_screen, self.reflect_screen):
            screen.set_ink(PALETTES[self.theme]["fg"])
        self.toast = Toast(self.container)
        self.resume_banner = UpdateBanner(self.container, self._resume_session, self._discard_resume)
        self.group_banner = UpdateBanner(self.container, self._save_offered_group, lambda: self.group_banner.hide())
        self._offered_group = ""
        self.last_summary: list[str] = []
        self.vault = None if private else Vault(self.store.dir)
        self._password_offered: set[str] = set()
        self.koala: QWebEngineView | None = None  # easter egg, criado no primeiro Ctrl+1
        self._koala_count = 0
        self._koala_timer = QTimer(self, singleShot=True, interval=9000, timeout=self.hide_koala)

        # Atualizações: confere no GitHub uns segundos depois de abrir e a cada 6 h
        # (o Updater respeita o limite de uma verificação por dia).
        self.update_banner = UpdateBanner(self.container, self._start_update, self._dismiss_update)
        self._pending_update: tuple[str, bool] | None = None
        self.updater = Updater(self.store, __version__, self)
        self.updater.available.connect(self._on_update_available)
        self.updater.uptodate.connect(lambda: self.toast.show_message(f"Você está na versão mais recente ({__version__})."))
        self.updater.progress.connect(lambda p: self.update_banner.busy(f"Baixando a atualização… {p}%"))
        self.updater.failed.connect(self.update_banner.error)
        self.updater.installing.connect(self._on_installing)
        QTimer.singleShot(6000, self.updater.check)
        self._update_timer = QTimer(self, interval=6 * 3600_000, timeout=self.updater.check)
        self._update_timer.start()

        self._setup_shortcuts()

        self._clock = QTimer(self, interval=1000, timeout=self._tick)
        self._clock.start()
        self._edge = QTimer(self, interval=100, timeout=self._watch_edge)
        self._edge.start()
        self._archiver = QTimer(self, interval=60_000, timeout=self._auto_archive)
        self._archiver.start()
        self._theme_timer = QTimer(self, interval=5 * 60_000, timeout=self.apply_theme)
        self._theme_timer.start()
        hints = QGuiApplication.styleHints()
        if hasattr(hints, "colorSchemeChanged"):
            hints.colorSchemeChanged.connect(lambda _: self.apply_theme())

        # Botões laterais do mouse e gesto de deslizar no touchpad, em qualquer parte da janela.
        QApplication.instance().installEventFilter(self)
        self._save_timer = QTimer(self, singleShot=True, interval=1500, timeout=self._save_tabs)

        restored = False
        if not start_url and self.store.config.get("restaurar_abas", True):
            restored = self._restore_tabs()
        if not restored:
            first = self.new_tab(to_url(start_url, self.store.config["busca"]) if start_url else None)
            if first is not None and not start_url:
                self._welcome_or_news(first)
        else:
            self._welcome_or_news(None)
        if not private:
            QTimer.singleShot(800, self._offer_resume)

    # ------------------------------------------------------------------
    # Atalhos
    # ------------------------------------------------------------------
    def _setup_shortcuts(self) -> None:
        def sc(keys, fn):
            QShortcut(QKeySequence(keys), self).activated.connect(fn)

        sc("Ctrl+K", lambda: self._screen_open() or self.palette.open())
        sc("Ctrl+L", lambda: self._screen_open() or self.palette.open(self._current_url_text()))
        sc("Ctrl+T", lambda: self.new_tab())
        sc("Ctrl+W", lambda: self.close_tab(self.current_tab()))
        sc("Ctrl+B", self.toggle_sidebar_pin)
        sc("Ctrl+D", self.save_current_for_later)
        sc("Ctrl+Shift+F", self.toggle_session)
        sc("Alt+R", self.toggle_reader)
        sc("Ctrl+R", lambda: self._page_action(QWebEnginePage.WebAction.Reload))
        sc("F5", lambda: self._page_action(QWebEnginePage.WebAction.Reload))
        sc("Alt+Left", lambda: self._page_action(QWebEnginePage.WebAction.Back))
        sc("Alt+Right", lambda: self._page_action(QWebEnginePage.WebAction.Forward))
        sc("F11", self.toggle_fullscreen)
        sc("Ctrl+Tab", self.switch_recent)                # aba usada antes desta
        sc("Ctrl+Shift+Tab", lambda: self._cycle_tab(-1))
        sc("Ctrl+PgDown", lambda: self._cycle_tab(1))
        sc("Ctrl+PgUp", lambda: self._cycle_tab(-1))
        sc("Ctrl+Shift+D", self.toggle_split)
        sc("Ctrl+Shift+P", self.toggle_float)
        sc("Ctrl+Shift+E", self.show_plugins)
        sc("Ctrl+Shift+N", lambda: self.open_window(private=True))
        sc("Ctrl+Shift+G", self.save_tabs_as_group)
        sc("Ctrl+Shift+H", self.mark_selection)
        sc("Alt+S", self.summarize_page)
        sc("Ctrl+Shift+L", self.fill_password)
        sc("Esc", self._escape)
        sc("Ctrl+1", self.show_koala)  # easter egg
        sc("Ctrl+F", self.open_find)
        sc(QKeySequence.StandardKey.ZoomIn, lambda: self.zoom(0.1))
        sc("Ctrl+=", lambda: self.zoom(0.1))
        sc(QKeySequence.StandardKey.ZoomOut, lambda: self.zoom(-0.1))
        sc("Ctrl+0", lambda: self.zoom(None))
        sc("Ctrl+P", self.save_pdf)
        sc("Ctrl+Shift+T", self.reopen_tab)
        sc("Ctrl+Shift+S", self.show_week)
        if sys.platform == "darwin":
            # No Mac, Ctrl vira ⌘ e ⌘Tab é do sistema: trocar de aba usa ⌃Tab (Meta no Qt).
            sc("Meta+Tab", self.switch_recent)
            sc("Meta+Shift+Tab", lambda: self._cycle_tab(-1))
            sc("Ctrl+Meta+F", self.toggle_fullscreen)

    def _screen_open(self) -> bool:
        return (self.enter_screen.isVisible() or self.reflect_screen.isVisible()
                or (self.break_view is not None and self.break_view.isVisible()))

    def _focus_page(self) -> None:
        tab = self.current_tab()
        if tab:
            tab.view.setFocus()

    def _escape(self) -> None:
        if self.koala is not None and self.koala.isVisible():
            self.hide_koala()
        elif self.find_bar.isVisible():
            self.close_find()
        elif self.break_view is not None and self.break_view.isVisible():
            self.end_break()
        elif self.enter_screen.isVisible():
            self.enter_screen.cancel()
        elif self.reflect_screen.isVisible():
            self.reflect_screen.finish(None)
        elif self.palette.isVisible():
            self.palette.hide()
        elif self.sidebar.isVisible():
            self.sidebar_pinned = False
            self.sidebar.hide()
        else:
            self._page_action(QWebEnginePage.WebAction.Stop)

    # ------------------------------------------------------------------
    # Abas
    # ------------------------------------------------------------------
    def max_tabs(self) -> int:
        return int(self.store.config["max_abas"])

    def current_tab(self) -> Tab | None:
        widget = self.stack.currentWidget()
        return next((t for t in self.tabs if t.view is widget), None)

    def new_tab(self, url: str | None = None, switch: bool = True, home: bool = True,
                lazy: bool = False, lazy_title: str = "") -> Tab | None:
        if len(self.tabs) >= self.max_tabs():
            self.toast.show_message(
                f"Limite de {self.max_tabs()} abas. Feche uma ou guarde para depois (Ctrl+D).")
            return None
        view = QWebEngineView()
        page = ModoPage(self.profile, self, view)
        view.setPage(page)
        tab = Tab(view, page)
        self.tabs.append(tab)
        self.stack.addWidget(view)
        self._wire(tab, page)

        if url and lazy:
            tab.pending_url, tab.pending_title = url, lazy_title
        elif url:
            view.setUrl(QUrl(url))
        elif home:
            self.show_new_tab(page)
        if switch:
            self.switch_to(tab)
        else:
            self.sidebar.refresh()
        self._save_timer.start()
        return tab

    def _wire(self, tab: Tab, page: QWebEnginePage) -> None:
        """Liga os sinais de uma página à sua aba (usado também ao adotar uma página pré-carregada)."""
        page.titleChanged.connect(lambda _: self._on_title_changed(tab))
        page.urlChanged.connect(lambda u: self._on_url_changed(tab, u))
        page.loadProgress.connect(lambda p: self._on_progress(tab, p))
        page.loadFinished.connect(lambda _: self._on_progress(tab, 100))
        page.loadFinished.connect(lambda ok: self._remember_history(tab, ok))
        page.loadFinished.connect(lambda ok: self._auto_reader(tab, ok))
        page.loadFinished.connect(lambda ok: self._apply_plugins(tab) if ok else None)
        page.loadFinished.connect(lambda ok: self._restore_marks(tab) if ok else None)
        page.loadFinished.connect(lambda ok: self._offer_password(tab) if ok else None)
        page.iconChanged.connect(lambda icon: self._on_icon(tab, icon))
        if hasattr(page, "findTextFinished"):
            page.findTextFinished.connect(lambda r: self._on_find_result(tab, r))
        page.pdfPrintingFinished.connect(self._on_pdf_done)
        self._connect_permissions(page)

    def switch_to(self, tab: Tab) -> None:
        if tab.place == "float":
            self.floats[tab].raise_()
            self.floats[tab].activateWindow()
            return
        previous = self.current_tab()
        if tab.place == "split":
            # Clicar na aba da direita troca os lados.
            self.close_split()
            self.switch_to(tab)
            if previous is not None and previous is not tab:
                self.open_split(previous)
            return
        if previous is not None and previous is not tab and previous.view.isVisible():
            self._capture_preview(previous)
        self.stack.setCurrentWidget(tab.view)
        self._wake(tab)
        tab.last_active = time.time()
        if tab in self.mru:
            self.mru.remove(tab)
        self.mru.insert(0, tab)
        self.setWindowTitle(f"{tab.title()} · {self._title_suffix()}")
        tab.view.setFocus()
        self.sidebar.refresh()
        self._save_timer.start()

    def switch_recent(self) -> None:
        """Ctrl+Tab: volta para a aba usada antes desta, como o Alt+Tab do sistema."""
        cur = self.current_tab()
        for tab in self.mru:
            if tab is not cur and tab in self.tabs and tab.place == "stack":
                self.switch_to(tab)
                return

    def _wake(self, tab: Tab) -> None:
        if tab.pending_url:
            url, tab.pending_url = tab.pending_url, None
            tab.view.setUrl(QUrl(url))
        elif tab.page.lifecycleState() != QWebEnginePage.LifecycleState.Active:
            tab.page.setLifecycleState(QWebEnginePage.LifecycleState.Active)

    def sleep_tab(self, tab: Tab) -> bool:
        """Faz a aba dormir: libera memória e CPU; ela acorda ao ser aberta."""
        if tab is self.current_tab() or tab.place != "stack" or tab.pending_url:
            return False
        recommended = tab.page.recommendedState()
        if recommended == QWebEnginePage.LifecycleState.Active:
            return False
        tab.page.setLifecycleState(recommended)
        return True

    def _capture_preview(self, tab: Tab) -> None:
        try:
            pix = tab.view.grab()
            if not pix.isNull():
                tab.preview = pix.scaledToWidth(280, Qt.TransformationMode.SmoothTransformation)
        except RuntimeError:
            pass

    def _on_icon(self, tab: Tab, icon) -> None:
        tab.icon = icon if icon is not None and not icon.isNull() else None
        if self.sidebar.isVisible():
            self.sidebar.refresh()

    def close_tab(self, tab: Tab | None) -> None:
        if tab is None:
            return
        if tab.place == "split":
            self.close_split()
        elif tab.place == "float":
            window = self.floats.pop(tab)
            window.layout().removeWidget(tab.view)
            tab.view.setParent(None)
            self.stack.addWidget(tab.view)
            tab.place = "stack"
            window.tab = None
            window.close()
        if not tab.is_internal():
            self.closed_tabs.append((tab.url_text(), tab.title()))
            del self.closed_tabs[:-20]
        if len(self.tabs) == 1:
            tab.pending_url = None
            self.show_new_tab(tab.page)
            self._save_timer.start()
            return
        idx = self.tabs.index(tab)
        was_current = tab is self.current_tab()
        self.tabs.remove(tab)
        if tab in self.mru:
            self.mru.remove(tab)
        self.stack.removeWidget(tab.view)
        tab.page.deleteLater()
        tab.view.deleteLater()
        if was_current:
            nxt = next((t for t in self.mru if t.place == "stack"), None) or self.tabs[min(idx, len(self.tabs) - 1)]
            self.switch_to(nxt)
        else:
            self.sidebar.refresh()
        self._save_timer.start()

    def reopen_tab(self) -> None:
        if not self.closed_tabs:
            self.toast.show_message("Nenhuma aba fechada para reabrir.")
            return
        url, _title = self.closed_tabs[-1]
        cur = self.current_tab()
        if cur is not None and cur.is_internal():
            self.closed_tabs.pop()
            cur.view.setUrl(QUrl(url))
        elif self.new_tab(url) is not None:
            self.closed_tabs.pop()

    # Restaurar a sessão -------------------------------------------------
    def _save_tabs(self) -> None:
        cur = self.current_tab()
        kept = [t for t in self.tabs if t.url_text()]
        tabs = [{"url": t.url_text(), "titulo": t.title(), "zoom": round(t.view.zoomFactor(), 2)} for t in kept]
        self.store.save_tabs(tabs, kept.index(cur) if cur in kept else 0)

    def _restore_tabs(self) -> bool:
        saved, current = self.store.load_tabs()
        saved = saved[: self.max_tabs()]
        if not saved:
            return False
        current = min(max(current, 0), len(saved) - 1)
        for i, item in enumerate(saved):
            tab = self.new_tab(item["url"], switch=False, lazy=True, lazy_title=item.get("titulo", ""))
            if tab is not None and item.get("zoom"):
                tab.view.setZoomFactor(float(item["zoom"]))
        self.switch_to(self.tabs[current])
        return True

    def _remember_history(self, tab: Tab, ok: bool) -> None:
        url = tab.page.url()
        if ok and url.scheme() in ("http", "https") and url.host() != INTERNAL_HOST:
            self.store.add_history(url.toString(), tab.page.title())

    def _cycle_tab(self, step: int) -> None:
        cur = self.current_tab()
        order = [t for t in self.tabs if t.place == "stack"]
        if cur in order and len(order) > 1:
            self.switch_to(order[(order.index(cur) + step) % len(order)])

    def close_duplicates(self) -> None:
        seen, dupes = set(), []
        for t in self.tabs:
            key = t.page.url().toString()
            if key in seen and not t.is_internal():
                dupes.append(t)
            seen.add(key)
        for t in dupes:
            self.close_tab(t)
        self.toast.show_message(f"{len(dupes)} aba(s) duplicada(s) fechada(s)")

    def create_window_page(self, window_type) -> QWebEnginePage:
        """Chamado quando um site pede para abrir link em nova aba/janela."""
        if len(self.tabs) >= self.max_tabs():
            return _LinkCatcher(self.profile, self)
        background = window_type == QWebEnginePage.WebWindowType.WebBrowserBackgroundTab
        tab = self.new_tab(switch=not background, home=False)
        return tab.page

    def limit_reached_save(self, url: str) -> None:
        self.store.add_read_later(url)
        self.sidebar.refresh()
        self.toast.show_message("Limite de abas atingido: o link foi para “Ler depois”.")

    def _on_title_changed(self, tab: Tab) -> None:
        if tab is self.current_tab():
            self.setWindowTitle(f"{tab.title()} · {self._title_suffix()}")
        if self.sidebar.isVisible():
            self.sidebar.refresh()

    def _on_url_changed(self, tab: Tab, url: QUrl) -> None:
        if url.scheme() in ("http", "https") and url.host() != INTERNAL_HOST:
            tab.page.last_good_url = QUrl(url)
        self._save_timer.start()

    def _on_progress(self, tab: Tab, p: int) -> None:
        if tab is not self.current_tab():
            return
        self.loading.setValue(p)
        self.loading.setVisible(0 < p < 100)

    def _page_action(self, action) -> None:
        tab = self.current_tab()
        if tab:
            tab.page.triggerAction(action)

    def _current_url_text(self) -> str:
        tab = self.current_tab()
        return tab.url_text() if tab else ""

    # ------------------------------------------------------------------
    # Navegação
    # ------------------------------------------------------------------
    def open_text(self, text: str, new: bool = False) -> None:
        url = to_url(text, self.store.config["busca"], self.store.config.get("atalhos_busca", {}))
        if not url:
            return
        tab = self.current_tab()
        if new or tab is None:
            self.new_tab(url)
        elif not self._adopt_preload(tab, url):
            tab.pending_url = None
            tab.view.setUrl(QUrl(url))
            tab.view.setFocus()

    # Carregar antes do clique -------------------------------------------
    def preload_hint(self, url: str | None) -> None:
        """Chamado quando um resultado fica destacado na barra de comandos."""
        self._preload_wanted = url or ""
        self._preload_timer.start()

    def _do_preload(self) -> None:
        url = self._preload_wanted
        if not url or url == self._preload_url or self.should_block(host_of(url)):
            return
        if self._preload_page is None:
            self._preload_page = ModoPage(self.profile, self, self)
        self._preload_page.setAudioMuted(True)
        self._preload_url = url
        self._preload_page.setUrl(QUrl(url))

    def _adopt_preload(self, tab: Tab, url: str) -> bool:
        page = self._preload_page
        if page is None or not url or url.rstrip("/") != self._preload_url.rstrip("/"):
            return False
        self._preload_page, self._preload_url = None, ""
        old = tab.page
        page.setParent(tab.view)
        page.setAudioMuted(False)
        tab.view.setPage(page)
        tab.page = page
        tab.pending_url = None
        self._wire(tab, page)
        old.deleteLater()
        tab.view.setFocus()
        self._on_title_changed(tab)
        return True

    def show_new_tab(self, page: QWebEnginePage) -> None:
        s = self.session
        html = new_tab_html(
            s.intention if s else None,
            fmt_clock(s.remaining()) if s else None,
            self.store.read_later,
            theme=self.theme,
            ends_at=s.started + s.duration if s else None,
            mac=sys.platform == "darwin",
            recents=self.store.recent_intentions(),
            groups=self.store.groups(),
            profile="Janela privada · nada fica salvo" if self.private else self.profile_name,
        )
        page.setHtml(html, QUrl(f"{INTERNAL}/nova-aba"))

    def open_read_later(self, url: str) -> None:
        self.store.remove_read_later(url)
        self.open_text(url)
        self.sidebar.refresh()

    def save_current_for_later(self) -> None:
        tab = self.current_tab()
        if not tab or tab.is_internal():
            self.toast.show_message("Não há página para guardar.")
            return
        added = self.store.add_read_later(tab.page.url().toString(), tab.page.title())
        self.sidebar.refresh()
        self.toast.show_message("Guardado em “Ler depois”." if added else "Essa página já está na fila.")

    def _auto_reader(self, tab: Tab, ok: bool) -> None:
        if (ok and self.session and self.store.config.get("leitura_automatica", True)
                and not tab.is_internal() and tab.page.url().scheme() in ("http", "https")):
            tab.page.runJavaScript(READER_AUTO_JS, 0, lambda r: r == "on" and tab is self.current_tab()
                                   and self.toast.show_message("Modo leitura ativado. Alt+R para sair.", 3500))

    def toggle_reader(self) -> None:
        tab = self.current_tab()
        if tab and not tab.is_internal():
            tab.page.runJavaScript(READER_JS, 0, lambda r: r == "none" and self.toast.show_message(
                "Não encontrei um texto principal nesta página."))

    # ------------------------------------------------------------------
    # Ações das páginas internas (links https://modo.local/acao/...)
    # ------------------------------------------------------------------
    def handle_action(self, page: ModoPage, url: QUrl) -> None:
        action = url.path().rsplit("/", 1)[-1]
        target = QUrlQuery(url).queryItemValue("url", QUrl.ComponentFormattingOption.FullyDecoded)

        if action == "voltar":
            self._go_back_to_focus(page)
        elif action == "depois" and target:
            self.store.add_read_later(target)
            self.sidebar.refresh()
            self.toast.show_message("Guardado em “Ler depois”.")
            self._go_back_to_focus(page)
        elif action == "permitir" and target and self.session:
            minutes = int(self.store.config["minutos_permitidos"])
            self.session.allow_for(host_of(target), self.store.config["distracoes"], minutes)
            self.toast.show_message(f"Liberado por {minutes} minutos.")
            page.setUrl(QUrl(target))
        elif action == "abrir" and target:
            self.store.remove_read_later(target)
            self.sidebar.refresh()
            page.setUrl(QUrl(target))
        elif action == "sessao":
            self.end_break()
            self.start_session()
        elif action == "retomar":
            recents = self.store.recent_intentions()
            try:
                r = recents[int(QUrlQuery(url).queryItemValue("i"))]
            except (ValueError, IndexError):
                return
            if not self.session:
                self._begin_session(r["intencao"], int(r.get("minutos", 50)), r.get("sites") or [])
        elif action == "semana":
            self.show_week(page)
        elif action == "downloads":
            self.sidebar_pinned = True
            self._show_sidebar()
        elif action == "inicio":
            self.show_new_tab(page)
        elif action == "grupo":
            q = QUrlQuery(url)
            name = q.queryItemValue("nome", QUrl.ComponentFormattingOption.FullyDecoded)
            if q.queryItemValue("op") == "apagar":
                self.store.remove_group(name)
                self.toast.show_message(f"Grupo “{name}” apagado.")
                self.show_new_tab(page)
            else:
                self.open_group(name)
        elif action == "marcacoes":
            self.show_highlights(page)
        elif action == "apresentacao":
            self.show_tour(page)
        elif action == "sugestao":
            self._feedback_action(page, url)
        elif action == "importar":
            self.show_import(page)
        elif action == "importar-favoritos":
            self.import_favorites(QUrlQuery(url).queryItemValue("arquivo", QUrl.ComponentFormattingOption.FullyDecoded))
            self.show_import(page)
        elif action == "importar-senhas":
            path, _ = QFileDialog.getOpenFileName(self, "Senhas exportadas", str(Path.home()), "Arquivo CSV (*.csv)")
            if path:
                self.import_passwords_file(path)
            self.show_import(page)
        elif action == "senha":
            q = QUrlQuery(url)
            if q.queryItemValue("op") == "remover" and self.vault is not None:
                self.vault.remove(q.queryItemValue("id"))
            self.show_import(page)
        elif action == "favoritos":
            self.show_favorites(page)
        elif action == "favorito":
            self.store.remove_favorite(QUrlQuery(url).queryItemValue("url", QUrl.ComponentFormattingOption.FullyDecoded))
            self.show_favorites(page)
        elif action == "marcacao":
            q = QUrlQuery(url)
            self.store.remove_highlight(q.queryItemValue("url", QUrl.ComponentFormattingOption.FullyDecoded),
                                        q.queryItemValue("texto", QUrl.ComponentFormattingOption.FullyDecoded))
            self.show_highlights(page)
        elif action in ("plugin", "exemplo", "extensao", "instalar-loja", "instalar-extensao", "pasta-plugins"):
            self._plugins_action(page, action, QUrlQuery(url))

    def _go_back_to_focus(self, page: ModoPage) -> None:
        last = page.last_good_url
        if last and not self.should_block(host_of(last.toString())):
            page.setUrl(last)
        else:
            self.show_new_tab(page)

    # ------------------------------------------------------------------
    # Sessão de foco
    # ------------------------------------------------------------------
    def toggle_session(self) -> None:
        if self.session:
            self.end_session()
        else:
            self.start_session()

    # Enter ------------------------------------------------------------
    def start_session(self) -> None:
        if self.session or self._screen_open():
            return
        self.palette.hide()
        self.close_find()
        self.sidebar_pinned = False
        self.sidebar.hide()
        self.enter_screen.open(self.store.recent_intentions())

    def _begin_session(self, intention: str, minutes: int, only_sites: list | None = None) -> None:
        self.update_banner.hide()
        self.end_break()
        self.store.remember_intention(intention, minutes, list(only_sites or []))
        self.session = FocusSession(intention, minutes, only_sites=list(only_sites or []))
        self._save_active_session()
        for t in self.tabs:
            if t.place != "float" and not t.pending_url:
                self._apply_plugins(t)
        self.focus_bar.show()
        self.session_progress.show()
        self._update_focus_bar()
        self.sidebar.refresh()
        for tab in self.tabs:
            if tab.is_internal():
                self.show_new_tab(tab.page)
        self._focus_page()
        extra = f" Só {len(self.session.only_sites)} site(s) liberado(s)." if self.session.only_sites else ""
        self.toast.show_message(f"Modo foco ativado por {minutes} min.{extra} Bom trabalho.")
        self._plugin_event("entrar_foco", f"Modo foco ativado por {minutes} min.")

    # Reflect ----------------------------------------------------------
    def _save_active_session(self) -> None:
        s = self.session
        if s is None:
            self.store.save_active_session(None)
            return
        self.store.save_active_session({
            "intencao": s.intention, "inicio": s.started, "minutos": s.duration // 60,
            "sites": s.only_sites, "tempo": s.time_by_host, "bloqueios": s.blocked,
            "anuncios": s.ads_blocked, "avisado": s.warned,
        })

    def _offer_resume(self) -> None:
        """Se o MODO fechou no meio de uma sessão, pergunta se quer continuar de onde parou."""
        data = self.store.active_session()
        if not data or self.session:
            return
        try:
            remaining = float(data["inicio"]) + int(data["minutos"]) * 60 - time.time()
        except (KeyError, TypeError, ValueError):
            self.store.save_active_session(None)
            return
        if remaining < 60:
            self._discard_resume()
            return
        self._resume_data = data
        self.resume_banner.ask(f"Continuar “{data.get('intencao', '')}”? Faltam {fmt_clock(remaining)}.",
                               "Continuar", "Encerrar")

    def _resume_session(self) -> None:
        data = getattr(self, "_resume_data", None) or self.store.active_session()
        self.resume_banner.hide()
        if not data or self.session:
            return
        s = FocusSession(data["intencao"], int(data["minutos"]), now=float(data["inicio"]),
                         only_sites=data.get("sites") or [])
        s.time_by_host = dict(data.get("tempo") or {})
        s.blocked = dict(data.get("bloqueios") or {})
        s.ads_blocked = int(data.get("anuncios") or 0)
        s.warned = bool(data.get("avisado"))
        self.session = s
        self.focus_bar.show()
        self.session_progress.show()
        self._update_focus_bar()
        self.sidebar.refresh()
        for tab in self.tabs:
            if tab.is_internal() and tab.page.title() == "Nova aba":
                self.show_new_tab(tab.page)
        self.toast.show_message("Sessão retomada. Bom trabalho.")

    def _discard_resume(self) -> None:
        """Encerra a sessão que ficou aberta e guarda o que se sabe dela."""
        self.resume_banner.hide()
        data = self.store.active_session()
        if data:
            try:
                s = FocusSession(data["intencao"], int(data["minutos"]), now=float(data["inicio"]),
                                 only_sites=data.get("sites") or [])
                s.time_by_host = dict(data.get("tempo") or {})
                s.blocked = dict(data.get("bloqueios") or {})
                s.ads_blocked = int(data.get("anuncios") or 0)
                summary = s.summary()
                summary["duracao_s"] = int(sum(s.time_by_host.values()))
                summary["completa"] = False
                summary["avaliacao"] = None
                self.store.log_session(summary)
            except (KeyError, TypeError, ValueError):
                pass
        self.store.save_active_session(None)

    def end_session(self) -> None:
        if not self.session:
            return
        self.store.save_active_session(None)
        self._plugin_event("sair_foco")
        summary = self.session.summary()
        self._offered_group = self.session.intention
        self.session = None
        self.focus_bar.hide()
        self.session_progress.hide()
        self.palette.hide()
        self.sidebar_pinned = False
        self.sidebar.hide()
        self.sidebar.refresh()
        for tab in self.tabs:
            if tab.is_internal():
                self.show_new_tab(tab.page)
        self._pending_summary = summary
        self.reflect_screen.open(summary)

    def _finish_reflect(self, answer: str | None, pause: bool = False) -> None:
        """Guarda a sessão junto com a resposta a 'Você fez o que pretendia?'."""
        if self._pending_summary is not None:
            self._pending_summary["avaliacao"] = answer
            self.store.log_session(self._pending_summary)
            self._pending_summary = None
        self._plugin_event("reflect")
        self._offer_group()
        if pause:
            self.start_break()
            return
        self._focus_page()
        self._offer_pending_update()

    # Pausa com respiração --------------------------------------------
    BREAK_MINUTES = 5

    def start_break(self, minutes: int | None = None) -> None:
        minutes = minutes or self.BREAK_MINUTES
        if self.break_view is None:
            self.break_view = QWebEngineView(self.container)
            self.break_view.setPage(_OverlayPage(self.profile, {
                "sessao": lambda: (self.end_break(), self.start_session()),
                "fim-pausa": self.end_break,
            }, self.break_view))
        ends = time.time() + minutes * 60
        self.break_view.page().setHtml(breathe_html(self.theme, ends, minutes), QUrl(f"{INTERNAL}/pausa-respira"))
        self.break_view.setGeometry(self.container.rect())
        self.break_view.show()
        self.break_view.raise_()
        self._break_timer.start(minutes * 60_000)

    def end_break(self) -> None:
        self._break_timer.stop()
        if self.break_view is not None and self.break_view.isVisible():
            self.break_view.hide()
            self._focus_page()
            self._offer_pending_update()

    def _break_done(self) -> None:
        self.end_break()
        self.toast.show_message("Pausa concluída. Quando quiser, Ctrl+Shift+F para entrar de novo.", 5000)

    def show_week(self, page: QWebEnginePage | None = None) -> None:
        html = week_html(week_stats(self.store._load("sessoes.json", [])), self.theme)
        if page is None:
            cur = self.current_tab()
            if cur is not None and cur.is_internal():
                page = cur.page
            else:
                tab = self.new_tab(home=False)
                page = tab.page if tab else (cur.page if cur else None)
        if page is not None:
            page.setHtml(html, QUrl(f"{INTERNAL}/semana"))

    def _welcome_or_news(self, tab: Tab | None) -> None:
        """Primeiro uso: boas-vindas. Depois de atualizar: o que há de novo (uma vez)."""
        state = self.store.load_state()
        seen = state.get("versao_vista")
        if seen == __version__:
            return
        self.store.save_state(versao_vista=__version__)
        if tab is None:  # abas restauradas: as novidades abrem numa aba nova, se couber
            if seen and notes_for(__version__):
                tab = self.new_tab(home=False)
            if tab is None:
                return
        if not seen and not state.get("ultima_verificacao") and not self.store.read_later:
            self.show_tour(tab.page)
        elif notes_for(__version__):
            tab.page.setHtml(news_html(__version__, notes_for(__version__), self.theme), QUrl(f"{INTERNAL}/novidades"))

    def should_block(self, host: str) -> bool:
        return bool(self.session) and self.session.should_block(host, self.store.config["distracoes"])

    def show_block(self, page: ModoPage, host: str, target: str) -> None:
        if not self.session:
            page.setUrl(QUrl(target))
            return
        self.session.record_block(host)
        html = block_html(host, target, self.session.intention,
                          fmt_clock(self.session.remaining()),
                          int(self.store.config["minutos_permitidos"]), theme=self.theme,
                          ends_at=self.session.started + self.session.duration,
                          only_sites=bool(self.session.only_sites))
        page.setHtml(html, QUrl(f"{INTERNAL}/pausa"))

    def _update_focus_bar(self) -> None:
        if self.session:
            s = self.session
            self.focus_label.setText(f"FOCUS   ·   {s.intention}   ·   {fmt_clock(s.remaining())}")
            elapsed = 1 - s.remaining() / s.duration if s.duration else 1
            self.session_progress.setValue(int(elapsed * 1000))

    def _tick(self) -> None:
        if not self.session:
            return
        tab = self.current_tab()
        if tab and self.isActiveWindow() and not tab.is_internal():
            self.session.tick(host_of(tab.page.url().toString()))
        self._update_focus_bar()
        s = self.session
        if not s.warned and s.duration >= 600 and 0 < s.remaining() <= 120:
            s.warned = True
            self.toast.show_message("Faltam 2 minutos. Hora de fechar o raciocínio.", 6000)
        if self.session.is_over():
            QTimer.singleShot(0, self.end_session)

    # ------------------------------------------------------------------
    # Notificações e permissões
    # ------------------------------------------------------------------
    def _present_notification(self, notification) -> None:
        title, message = notification.title(), notification.message()
        if self.session:
            self.session.hold_notification(title, message)
        else:
            self.toast.show_message(f"{title}: {message}", 5000)

    def _connect_permissions(self, page: QWebEnginePage) -> None:
        signal = getattr(page, "featurePermissionRequested", None)
        if signal is None:
            return

        def on_request(origin: QUrl, feature) -> None:
            Policy = QWebEnginePage.PermissionPolicy
            if feature == QWebEnginePage.Feature.Notifications:
                page.setFeaturePermission(origin, feature, Policy.PermissionGrantedByUser)
                return
            what = PERMISSION_NAMES.get(feature.name, feature.name)
            answer = QMessageBox.question(self, "Permissão", f"Permitir que {origin.host()} use {what}?")
            granted = answer == QMessageBox.StandardButton.Yes
            page.setFeaturePermission(
                origin, feature, Policy.PermissionGrantedByUser if granted else Policy.PermissionDeniedByUser)

        signal.connect(on_request)

    # ------------------------------------------------------------------
    # Barra lateral escondida: aparece ao encostar o mouse na borda esquerda
    # ------------------------------------------------------------------
    def _watch_edge(self) -> None:
        if (not self.isActiveWindow() or self.palette.isVisible() or self.sidebar_pinned
                or self._screen_open()):
            return
        pos = self.container.mapFromGlobal(QCursor.pos())
        inside = self.container.rect().contains(pos)
        if not self.sidebar.isVisible():
            if inside and pos.x() <= 4:
                self._show_sidebar()
        elif not inside or pos.x() > Sidebar.WIDTH + 40:
            self.sidebar.hide()

    def _show_sidebar(self) -> None:
        self.sidebar.refresh()
        self.sidebar.setGeometry(0, 0, Sidebar.WIDTH, self.container.height())
        was_visible = self.sidebar.isVisible()
        self.sidebar.show()
        self.sidebar.raise_()
        if not was_visible:
            slide_in(self.sidebar, QPoint(-Sidebar.WIDTH, 0), QPoint(0, 0))

    def toggle_sidebar_pin(self) -> None:
        self.sidebar_pinned = not self.sidebar.isVisible() or not self.sidebar_pinned
        if self.sidebar_pinned:
            self._show_sidebar()
        else:
            self.sidebar.hide()

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        if not hasattr(self, "update_banner"):
            return
        for screen in (self.enter_screen, self.reflect_screen):
            if screen.isVisible():
                screen.setGeometry(self.container.rect())
        if self.koala is not None and self.koala.isVisible():
            self._place_koala()
        if self.break_view is not None and self.break_view.isVisible():
            self.break_view.setGeometry(self.container.rect())
        if self.find_bar.isVisible():
            self.find_bar.open(self._top_offset())
        if self.update_banner.isVisible():
            self.update_banner.place()
        if self.sidebar.isVisible():
            self.sidebar.setGeometry(0, 0, Sidebar.WIDTH, self.container.height())
        if self.palette.isVisible():
            self.palette.open(self.palette.edit.text())

    def toggle_fullscreen(self) -> None:
        self.showNormal() if self.isFullScreen() else self.showFullScreen()

    # ------------------------------------------------------------------
    # Apresentação, sugestões
    # ------------------------------------------------------------------
    def _internal_page(self, page: QWebEnginePage | None) -> QWebEnginePage | None:
        if page is not None:
            return page
        cur = self.current_tab()
        if cur is not None and cur.is_internal():
            return cur.page
        tab = self.new_tab(home=False)
        return tab.page if tab else (cur.page if cur else None)

    def show_tour(self, page: QWebEnginePage | None = None) -> None:
        found = [] if self.private else IM.find_browser_profiles()
        page = self._internal_page(page)
        if page is not None:
            page.setHtml(welcome_html(self.theme, found[0]["navegador"] if found else ""),
                         QUrl(f"{INTERNAL}/boas-vindas"))

    @staticmethod
    def system_label() -> str:
        name = {"Darwin": "macOS"}.get(platform.system(), platform.system())
        version = platform.mac_ver()[0] if name == "macOS" else platform.release()
        return f"{name} {version}".strip()

    def feedback_text(self, kind: str, text: str) -> str:
        return (f"[{kind}] {text.strip()}\n\n---\nMODO {__version__} · {self.system_label()} · Qt {qVersion()}")

    def show_feedback(self, page: QWebEnginePage | None = None, sent: str = "") -> None:
        page = self._internal_page(page)
        if page is not None:
            html = feedback_html(self.theme, __version__, self.system_label(),
                                 bool(self.store.config.get("email_sugestoes")), sent)
            page.setHtml(html, QUrl(f"{INTERNAL}/sugestao"))

    def _feedback_action(self, page: QWebEnginePage, url: QUrl) -> None:
        from urllib.parse import parse_qs
        form = {k: v[0] for k, v in parse_qs(url.query(QUrl.ComponentFormattingOption.FullyEncoded)).items()}
        op, text = form.get("op", ""), form.get("texto", "").strip()
        if not op:
            self.show_feedback(page)
            return
        if not text:
            self.toast.show_message("Escreva a sugestão antes de enviar.")
            return
        kind = form.get("tipo", "Ideia")
        body = self.feedback_text(kind, text)
        title = f"[{kind}] " + " ".join(text.split())[:70]
        if op == "copiar":
            QApplication.clipboard().setText(body)
            self.show_feedback(page, "Texto copiado. Cole onde preferir: WhatsApp, e-mail, Telegram. Obrigado!")
        elif op == "email" and self.store.config.get("email_sugestoes"):
            q = QUrlQuery()
            q.addQueryItem("subject", f"MODO · {title}")
            q.addQueryItem("body", body)
            mail = QUrl(f"mailto:{self.store.config['email_sugestoes']}")
            mail.setQuery(q)
            QDesktopServices.openUrl(mail)
            self.show_feedback(page, "Abri o seu programa de e-mail com a mensagem pronta. Obrigado!")
        elif op == "github":
            q = QUrlQuery()
            q.addQueryItem("title", title)
            q.addQueryItem("body", body)
            issue = QUrl("https://github.com/ModoBrowser/ModoBrowser/issues/new")
            issue.setQuery(q)
            self.new_tab(issue.toString())

    # ------------------------------------------------------------------
    # Favoritos e senhas de outro navegador
    # ------------------------------------------------------------------
    def show_import(self, page: QWebEnginePage | None = None) -> None:
        page = self._internal_page(page)
        if page is None:
            return
        vault = self.vault
        html = import_html(self.theme, IM.find_browser_profiles(), len(self.store.favorites()),
                           vault.name if vault else "", bool(vault and vault.available),
                           vault.all() if vault else [])
        page.setHtml(html, QUrl(f"{INTERNAL}/importar"))

    def import_favorites(self, path: str) -> int:
        allowed = {str(p["arquivo"]) for p in IM.find_browser_profiles()}
        if path not in allowed:  # só os arquivos de favoritos que o próprio MODO encontrou
            self.toast.show_message("Não encontrei esses favoritos.")
            return 0
        try:
            items = IM.read_bookmarks(Path(path))
        except (OSError, ValueError):
            self.toast.show_message("Não consegui ler os favoritos desse navegador.")
            return 0
        added = self.store.add_favorites(items)
        self.toast.show_message(f"{added} favorito(s) trazido(s)." if added else "Esses favoritos já estavam no MODO.")
        return added

    def import_passwords_file(self, path: str, ask: bool = True) -> int:
        if self.vault is None or not self.vault.available:
            self.toast.show_message("Não há um cofre de senhas disponível neste computador.")
            return 0
        try:
            rows = IM.parse_passwords_csv(Path(path).read_text(encoding="utf-8-sig"))
        except (OSError, UnicodeDecodeError, ValueError) as e:
            self.toast.show_message(str(e) if isinstance(e, ValueError) else "Não consegui ler esse arquivo.")
            return 0
        if not rows:
            self.toast.show_message("Nenhuma senha de site encontrada nesse arquivo.")
            return 0
        if ask and QMessageBox.question(
                self, "Importar senhas",
                f"Importar {len(rows)} senha(s) para o {self.vault.name}?") != QMessageBox.StandardButton.Yes:
            return 0
        try:
            count = self.vault.import_rows(rows)
        except (OSError, subprocess.SubprocessError) as e:
            self.toast.show_message(f"O cofre do sistema recusou guardar as senhas: {e}")
            return 0
        self.toast.show_message(f"{count} senha(s) guardada(s) no {self.vault.name}.")
        if ask and QMessageBox.question(
                self, "Apagar o arquivo?",
                "O arquivo .csv guarda as senhas sem nenhuma proteção. Apagar agora?") == QMessageBox.StandardButton.Yes:
            try:
                Path(path).unlink()
            except OSError:
                self.toast.show_message("Não consegui apagar o arquivo. Apague-o você mesmo.")
        return count

    def _password_page_ok(self, tab: Tab) -> bool:
        url = tab.page.url()
        return url.scheme() == "https" or (url.scheme() == "http" and url.host() in ("127.0.0.1", "localhost"))

    def fill_password(self, entry_id: str | None = None) -> None:
        tab = self.current_tab()
        if self.vault is None or tab is None or tab.is_internal() or not self._password_page_ok(tab):
            self.toast.show_message("Abra a página de login de um site (https) para preencher a senha.")
            return
        logins = self.vault.logins_for(tab.page.url().host())
        if entry_id:
            logins = [i for i in logins if i["id"] == entry_id]
        if not logins:
            self.toast.show_message("Nenhuma senha guardada para este site.")
            return
        if len(logins) > 1:
            self.palette.open("Preencher senha")
            return
        login = logins[0]
        try:
            secret = self.vault.password(login["id"])
        except (OSError, subprocess.SubprocessError):
            secret = None
        if not secret:
            self.toast.show_message("O cofre do sistema não liberou essa senha.")
            return
        tab.page.runJavaScript(fill_js(login["usuario"], secret), APP_WORLD,
                               lambda r: self.toast.show_message(
                                   "Senha preenchida." if r == "senha" else
                                   "Usuário preenchido. A senha vai na próxima tela: aperte Ctrl+Shift+L de novo." if r
                                   else "Não achei os campos de login nesta página."))

    def _offer_password(self, tab: Tab) -> None:
        if self.vault is None or tab.is_internal() or not self._password_page_ok(tab):
            return
        host = tab.page.url().host()
        if host in self._password_offered or not self.vault.logins_for(host):
            return

        def check(has_field) -> None:
            if has_field and tab is self.current_tab():
                self._password_offered.add(host)
                self.toast.show_message("Senha guardada para este site. Ctrl+Shift+L preenche.", 5000)
        tab.page.runJavaScript(HAS_PASSWORD_FIELD_JS, APP_WORLD, check)

    def add_current_to_favorites(self) -> None:
        tab = self.current_tab()
        if tab is None or tab.is_internal() or not tab.url_text().startswith(("http://", "https://")):
            self.toast.show_message("Abra uma página para guardar nos favoritos.")
            return
        added = self.store.add_favorites([{"url": tab.url_text(), "titulo": tab.title(), "pasta": "Favoritos"}])
        self.toast.show_message("Adicionada aos favoritos." if added else "Essa página já está nos favoritos.")

    def show_favorites(self, page: QWebEnginePage | None = None) -> None:
        page = self._internal_page(page)
        if page is not None:
            page.setHtml(favorites_html(self.theme, self.store.favorites()), QUrl(f"{INTERNAL}/favoritos"))

    # ------------------------------------------------------------------
    # Janelas: perfis e janela privada
    # ------------------------------------------------------------------
    def _title_suffix(self) -> str:
        if self.private:
            return "MODO · Janela privada"
        return f"MODO · {self.profile_name}" if self.profile_name else "MODO"

    def open_window(self, store_dir=None, private: bool = False, url: str | None = None) -> "MainWindow":
        window = MainWindow(url, store_dir=store_dir, private=private)
        window.resize(self.size())
        window.move(self.pos() + QPoint(36, 36))
        window.show()
        return window

    def open_profile(self, folder) -> "MainWindow":
        return self.open_window(store_dir=folder)

    def new_profile(self, name: str | None = None) -> "MainWindow | None":
        if name is None:
            name, ok = QInputDialog.getText(self, "Novo perfil", "Nome do perfil (ex.: Trabalho, Pessoal):")
            if not ok:
                return None
        try:
            folder = create_profile(name)
        except (OSError, ValueError) as e:
            self.toast.show_message(str(e))
            return None
        return self.open_profile(folder)

    # ------------------------------------------------------------------
    # Grupos de abas (por intenção)
    # ------------------------------------------------------------------
    def _web_tabs(self) -> list[dict]:
        return [{"url": t.url_text(), "titulo": t.title()} for t in self.tabs
                if t.url_text().startswith(("http://", "https://"))]

    def save_tabs_as_group(self, name: str | None = None) -> dict | None:
        tabs = self._web_tabs()
        if not tabs:
            self.toast.show_message("Não há páginas abertas para guardar.")
            return None
        if name is None:
            default = self.session.intention if self.session else ""
            name, ok = QInputDialog.getText(self, "Guardar abas", f"Nome do grupo ({len(tabs)} aba(s)):", text=default)
            if not ok:
                return None
        group = self.store.save_group(name, tabs)
        self.toast.show_message(f"Grupo “{group['nome']}” guardado com {len(group['abas'])} aba(s).")
        self._refresh_new_tabs()
        return group

    def open_group(self, name: str) -> None:
        group = self.store.group(name)
        if not group:
            self.toast.show_message("Esse grupo não existe mais.")
            return
        cur = self.current_tab()
        first = None
        for item in group["abas"]:
            tab = self.new_tab(item["url"], switch=False, lazy=True, lazy_title=item.get("titulo", ""))
            first = first or tab
        if first is not None:
            if cur is not None and cur.is_internal() and cur.page.title() == "Nova aba":
                self.close_tab(cur)
            self.switch_to(first)
            self.toast.show_message(f"Grupo “{group['nome']}” aberto. As outras abas carregam quando você for a elas.")

    def _offer_group(self) -> None:
        name = self._offered_group
        count = len(self._web_tabs())
        if name and count >= 2 and not self.private:
            self.group_banner.ask(f"Guardar as {count} abas como o grupo “{name}”?", "Guardar", "Agora não")

    def _save_offered_group(self) -> None:
        self.group_banner.hide()
        if self._offered_group:
            self.save_tabs_as_group(self._offered_group)

    def _refresh_new_tabs(self) -> None:
        for t in self.tabs:
            if t.is_internal() and t.page.title() == "Nova aba":
                self.show_new_tab(t.page)

    # ------------------------------------------------------------------
    # Resumo da página
    # ------------------------------------------------------------------
    def summarize_page(self) -> None:
        tab = self.current_tab()
        if tab is None or tab.is_internal() or tab.page.url().scheme() not in ("http", "https"):
            self.toast.show_message("Abra uma página para resumir.")
            return
        tab.page.runJavaScript(RS.EXTRACT_JS, APP_WORLD, lambda raw: self._on_page_text(tab, raw))

    def _on_page_text(self, tab: Tab, raw) -> None:
        try:
            data = json.loads(raw or "{}")
        except (TypeError, ValueError):
            data = {}
        text, title = data.get("text", ""), data.get("title") or tab.title()
        if len(text.split()) < 60:
            self.toast.show_message("Esta página tem pouco texto para resumir.")
            return
        config = self.store.config
        if config.get("resumo_ia") and config.get("ia_chave") and not self.private:
            self._summarize_with_ai(tab, title, text)
            return
        items = RS.summarize(text, 5)
        if not items:
            self.toast.show_message("Não consegui separar as frases desta página.")
            return
        self._show_summary(tab, title, items,
                           f"≈ {RS.reading_minutes(text)} min de leitura · feito no seu computador, nada foi enviado.")

    def _summarize_with_ai(self, tab: Tab, title: str, text: str) -> None:
        req = QNetworkRequest(QUrl(RS.AI_URL))
        req.setHeader(QNetworkRequest.KnownHeaders.ContentTypeHeader, "application/json")
        req.setRawHeader(b"x-api-key", str(self.store.config["ia_chave"]).encode())
        req.setRawHeader(b"anthropic-version", b"2023-06-01")
        model = str(self.store.config.get("ia_modelo") or "claude-haiku-5-5")
        reply = self._net.post(req, RS.ai_request_body(title, text, model))
        self.toast.show_message("Resumindo com IA…")

        def done() -> None:
            reply.deleteLater()
            items: list[str] = []
            if reply.error() == QNetworkReply.NetworkError.NoError:
                try:
                    items = RS.parse_ai_response(bytes(reply.readAll()))
                except (ValueError, KeyError, TypeError):
                    items = []
            if items:
                self._show_summary(tab, title, items, f"Resumo feito pelo Claude ({model}).")
            else:
                self._show_summary(tab, title, RS.summarize(text, 5),
                                   "A IA não respondeu; este resumo foi feito no seu computador.")
        reply.finished.connect(done)

    def _show_summary(self, tab: Tab, title: str, items: list[str], note: str) -> None:
        self.last_summary = items
        c = PALETTES[self.theme]
        colors = {"bg": c["surface"], "fg": c["fg"], "line": c["line2"], "muted": c["muted"], "accent": c["accent"]}
        try:
            tab.page.runJavaScript(RS.panel_js(title, items, note, colors), APP_WORLD)
        except RuntimeError:  # a aba foi fechada enquanto o resumo era feito
            pass

    # ------------------------------------------------------------------
    # Marcações de texto
    # ------------------------------------------------------------------
    def mark_selection(self) -> None:
        tab = self.current_tab()
        if tab is None or tab.is_internal() or tab.page.url().scheme() not in ("http", "https"):
            self.toast.show_message("Abra uma página e selecione um trecho para marcar.")
            return
        if tab.page.url().path().lower().endswith(".pdf"):
            self.toast.show_message("Em PDFs as marcações ainda não funcionam.")
            return
        tab.page.runJavaScript(RS.mark_selection_js(MARK_COLOR), APP_WORLD, lambda text: self._on_marked(tab, text))

    def _on_marked(self, tab: Tab, text) -> None:
        if not text:
            self.toast.show_message("Selecione um trecho da página e aperte Ctrl+Shift+H.")
            return
        if self.private:
            self.toast.show_message("Trecho marcado (na janela privada, não fica salvo).")
            return
        self.store.add_highlight(tab.page.url().toString(), tab.page.title(), str(text))
        self.toast.show_message("Trecho marcado. Veja todos em “Marcações”.")

    def _restore_marks(self, tab: Tab) -> None:
        if tab.is_internal() or tab.page.url().scheme() not in ("http", "https"):
            return
        texts = self.store.page_highlights(tab.page.url().toString())
        if texts:
            tab.page.runJavaScript(RS.restore_marks_js(texts, MARK_COLOR), APP_WORLD)

    def show_highlights(self, page: QWebEnginePage | None = None) -> None:
        html = highlights_html(self.theme, self.store.highlights())
        if page is None:
            cur = self.current_tab()
            if cur is not None and cur.is_internal():
                page = cur.page
            else:
                tab = self.new_tab(home=False)
                page = tab.page if tab else (cur.page if cur else None)
        if page is not None:
            page.setHtml(html, QUrl(f"{INTERNAL}/marcacoes"))

    # ------------------------------------------------------------------
    # Plugins do MODO
    # ------------------------------------------------------------------
    def _active_plugin_ids(self) -> list[str]:
        return list(self.store.config.get("plugins_ativos", []))

    def active_plugins(self) -> list[PL.Plugin]:
        ids = set(self._active_plugin_ids())
        return [p for p in self.plugins if p.id in ids]

    def reload_plugins(self) -> None:
        self.plugins = PL.load_plugins(self.plugins_dir)

    def _apply_plugins(self, tab: Tab) -> None:
        if tab.is_internal() or tab.page.url().scheme() not in ("http", "https"):
            return
        host = host_of(tab.page.url().toString())
        for plugin in self.active_plugins():
            if plugin.runs_on(host, self.session is not None):
                tab.page.runJavaScript(plugin.page_js(), APP_WORLD)

    def _plugin_event(self, name: str, lead: str = "") -> None:
        messages = [lead] if lead else []
        for plugin in self.active_plugins():
            action = plugin.eventos.get(name)
            if not action:
                continue
            if action.get("mensagem"):
                messages.append(str(action["mensagem"]))
            if isinstance(action.get("abrir"), str):
                self.new_tab(action["abrir"], switch=False)
        if len(messages) > (1 if lead else 0):
            self.toast.show_message("  ·  ".join(messages), 5000)

    def _run_plugin_command(self, command: dict) -> None:
        if isinstance(command.get("abrir"), str):
            self.open_text(command["abrir"])
        elif isinstance(command.get("js"), str):
            tab = self.current_tab()
            if tab is not None and not tab.is_internal():
                tab.page.runJavaScript(command["js"], APP_WORLD)

    def set_plugin_active(self, plugin_id: str, active: bool) -> None:
        ids = [i for i in self._active_plugin_ids() if i != plugin_id]
        if active:
            ids.append(plugin_id)
        self.store.config["plugins_ativos"] = ids
        self.store.save_config()
        if active:
            for t in self.tabs:
                if t.place != "float" and not t.pending_url:
                    self._apply_plugins(t)

    def install_example(self, example_id: str) -> bool:
        source = (EXAMPLES_DIR / example_id).resolve()
        if EXAMPLES_DIR.resolve() not in source.parents or not (source / "plugin.json").is_file():
            return False
        self.plugins_dir.mkdir(parents=True, exist_ok=True)
        target = self.plugins_dir / example_id
        if target.exists():
            shutil.rmtree(target)
        shutil.copytree(source, target)
        self.reload_plugins()
        self.set_plugin_active(example_id, True)
        return True

    def remove_plugin(self, plugin_id: str) -> None:
        target = (self.plugins_dir / plugin_id).resolve()
        if self.plugins_dir.resolve() in target.parents and target.is_dir():
            shutil.rmtree(target)
        self.set_plugin_active(plugin_id, False)
        self.reload_plugins()

    # ------------------------------------------------------------------
    # Extensões do Chrome
    # ------------------------------------------------------------------
    def installed_extensions(self) -> list:
        if self.ext_manager is None:
            return []
        return [e for e in self.ext_manager.extensions() if e.isInstalled()]

    def _find_extension(self, ext_id: str):
        return next((e for e in self.installed_extensions() if e.id() == ext_id), None)

    def _confirm_extension(self, summary: dict) -> bool:
        perms = PL.describe_permissions(summary)
        text = f"Instalar “{summary['nome']}” {summary['versao']}?"
        if perms:
            text += "\n\nEla poderá:\n• " + "\n• ".join(perms)
        answer = QMessageBox.question(self, "Instalar extensão", text)
        return answer == QMessageBox.StandardButton.Yes

    def install_extension_file(self, path: str, confirm: bool = True) -> bool:
        """Instala de uma pasta, .zip ou .crx. Retorna False se a pessoa cancelar ou houver erro."""
        if self.ext_manager is None:
            self.toast.show_message("Extensões precisam de uma versão mais nova do motor do MODO.")
            return False
        source = Path(path)
        try:
            summary = PL.manifest_summary(source)
        except (OSError, ValueError) as e:
            self.toast.show_message(f"Não consegui ler a extensão: {e}")
            return False
        if summary["manifesto"] != 3:
            self.toast.show_message("Só extensões Manifest V3 funcionam no MODO.")
            return False
        if confirm and not self._confirm_extension(summary):
            return False
        if source.is_file() and source.suffix.lower() == ".crx":
            data = PL.crx_to_zip(source.read_bytes())
            zipped = Path(tempfile.mkdtemp(prefix="modo-ext-")) / (source.stem + ".zip")
            zipped.write_bytes(data)
            source = zipped
        self.toast.show_message(f"Instalando {summary['nome']}…")
        self.ext_manager.installExtension(str(source))
        return True

    def install_from_webstore(self, text: str, confirm: bool = True) -> None:
        ext_id = PL.webstore_id(text)
        if ext_id is None:
            self.toast.show_message("Cole o link da extensão na Chrome Web Store.")
            return
        req = QNetworkRequest(QUrl(PL.crx_download_url(ext_id)))
        req.setAttribute(QNetworkRequest.Attribute.RedirectPolicyAttribute,
                         QNetworkRequest.RedirectPolicy.NoLessSafeRedirectPolicy)
        reply = self._net.get(req)
        self.toast.show_message("Baixando a extensão da Chrome Web Store…")
        reply.finished.connect(lambda: self._on_crx_downloaded(reply, ext_id, confirm))

    def _on_crx_downloaded(self, reply, ext_id: str, confirm: bool) -> None:
        reply.deleteLater()
        if reply.error() != QNetworkReply.NetworkError.NoError:
            self.toast.show_message("Não consegui baixar a extensão. Confira o link e a internet.")
            return
        target = Path(tempfile.mkdtemp(prefix="modo-ext-")) / f"{ext_id}.crx"
        target.write_bytes(bytes(reply.readAll()))
        self.install_extension_file(str(target), confirm)

    def _on_extension_installed(self, info) -> None:
        if info.error():
            self.toast.show_message(f"A extensão não foi instalada: {info.error()}", 6000)
        else:
            self.ext_manager.setExtensionEnabled(info, True)
            self.toast.show_message(f"{info.name()} instalada e ativa.")
        self._on_extension_changed()

    def _on_extension_changed(self, *_args) -> None:
        tab = self.current_tab()
        if tab is not None and tab.page.title() == "Plugins e extensões":
            QTimer.singleShot(150, lambda: self._refresh_plugins(tab.page))

    def set_extension_enabled(self, ext_id: str, enabled: bool) -> None:
        info = self._find_extension(ext_id)
        if info is not None:
            self.ext_manager.setExtensionEnabled(info, enabled)

    def remove_extension(self, ext_id: str) -> None:
        info = self._find_extension(ext_id)
        if info is not None:
            self.ext_manager.uninstallExtension(info)

    def open_extension_popup(self, ext_id: str) -> None:
        info = self._find_extension(ext_id)
        if info is None or not info.actionPopupUrl().isValid() or info.actionPopupUrl().isEmpty():
            self.toast.show_message("Esta extensão não tem janela própria.")
            return
        view = QWebEngineView()
        view.setPage(QWebEnginePage(self.profile, view))
        view.setWindowFlags(Qt.WindowType.Tool | Qt.WindowType.WindowStaysOnTopHint)
        view.setWindowTitle(info.name())
        view.resize(380, 540)
        view.setUrl(info.actionPopupUrl())
        geo = self.geometry()
        view.move(geo.right() - 400, geo.top() + 40)
        view.show()
        self._popups = [v for v in self._popups if v.isVisible()] + [view]

    # ------------------------------------------------------------------
    # Tela "Plugins e extensões"
    # ------------------------------------------------------------------
    def show_plugins(self, page: QWebEnginePage | None = None) -> None:
        self.reload_plugins()
        active = set(self._active_plugin_ids())

        def where(p: PL.Plugin) -> str:
            sites = "todos os sites" if "*" in p.sites else ", ".join(p.sites[:3])
            when = {"em_sessao": "durante o foco", "fora_de_sessao": "fora do foco"}.get(p.quando, "")
            extras = [x for x in (sites if (p.estilo or p.script) else "", when if (p.estilo or p.script) else "",
                                  f"{len(p.comandos)} comando(s)" if p.comandos else "",
                                  "eventos da sessão" if p.eventos else "") if x]
            return " · ".join(extras)

        installed_ids = {p.id for p in self.plugins}
        plugins = [{"id": p.id, "nome": p.nome, "descricao": p.descricao, "ativo": p.id in active, "onde": where(p)}
                   for p in self.plugins]
        examples = [{"id": p.id, "nome": p.nome, "descricao": p.descricao, "onde": where(p)}
                    for p in PL.load_plugins(EXAMPLES_DIR) if p.id not in installed_ids]
        extensions = [{"id": e.id(), "nome": e.name(), "descricao": e.description(), "erro": e.error(),
                       "versao": self._extension_version(e),
                       "ativa": e.isEnabled(),
                       "popup": bool(e.actionPopupUrl().isValid() and not e.actionPopupUrl().isEmpty())}
                      for e in self.installed_extensions()]
        html = plugins_html(self.theme, extensions, plugins, examples, self.ext_manager is not None)
        if page is None:
            cur = self.current_tab()
            if cur is not None and cur.is_internal():
                page = cur.page
            else:
                tab = self.new_tab(home=False)
                page = tab.page if tab else (cur.page if cur else None)
        if page is not None:
            page.setHtml(html, QUrl(f"{INTERNAL}/plugins"))

    def _refresh_plugins(self, page: QWebEnginePage) -> None:
        """Redesenha a tela de plugins, se a aba ainda existir e ainda for ela."""
        try:
            if page.title() == "Plugins e extensões":
                self.show_plugins(page)
        except RuntimeError:  # a aba (ou a janela) foi fechada
            pass

    @staticmethod
    def _extension_version(info) -> str:
        try:
            return PL.manifest_summary(Path(info.path()))["versao"]
        except (OSError, ValueError, KeyError):
            return ""

    def toggle_ai_summary(self) -> None:
        config = self.store.config
        if config.get("resumo_ia"):
            config["resumo_ia"] = False
            self.store.save_config()
            self.toast.show_message("Resumo com IA desligado. O resumo volta a ser feito no seu computador.")
            return
        if not config.get("ia_chave"):
            key, ok = QInputDialog.getText(self, "Resumo com IA",
                                           "Cole sua chave da API da Anthropic (console.anthropic.com).\n"
                                           "O texto das páginas que você resumir será enviado ao Claude.")
            if not ok or not key.strip():
                return
            config["ia_chave"] = key.strip()
        config["resumo_ia"] = True
        self.store.save_config()
        self.toast.show_message("Resumo com IA ligado (Alt+S).")

    def _plugins_action(self, page: QWebEnginePage, action: str, query: QUrlQuery) -> None:
        op = query.queryItemValue("op")
        item = query.queryItemValue("id")
        if action == "plugin" and item:
            if op == "remover":
                self.remove_plugin(item)
            else:
                self.set_plugin_active(item, op == "ativar")
        elif action == "exemplo" and item:
            if self.install_example(item):
                self.toast.show_message("Plugin instalado e ativo.")
        elif action == "extensao" and item:
            if op == "abrir":
                self.open_extension_popup(item)
                return
            if op == "remover":
                self.remove_extension(item)
            else:
                self.set_extension_enabled(item, op == "ativar")
        elif action == "instalar-loja":
            text = query.queryItemValue("url", QUrl.ComponentFormattingOption.FullyDecoded)
            self.install_from_webstore(text)
        elif action == "instalar-extensao":
            if query.queryItemValue("tipo") == "pasta":
                path = QFileDialog.getExistingDirectory(self, "Pasta da extensão")
            else:
                path, _ = QFileDialog.getOpenFileName(self, "Extensão", str(Path.home()), "Extensões (*.zip *.crx)")
            if path:
                self.install_extension_file(path)
        elif action == "pasta-plugins":
            self.plugins_dir.mkdir(parents=True, exist_ok=True)
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.plugins_dir)))
            return
        QTimer.singleShot(120, lambda: self._refresh_plugins(page))

    # ------------------------------------------------------------------
    # Sugestões de busca (desligadas por padrão: enviam o que você digita ao buscador)
    # ------------------------------------------------------------------
    def _want_suggestions(self, text: str) -> None:
        if not self.store.config.get("sugestoes_busca", False):
            return
        t = text.strip()
        if len(t) < 2 or ("." in t and " " not in t) or t in self._suggestions:
            return
        self._suggest_text = t
        self._suggest_timer.start()

    def _fetch_suggestions(self) -> None:
        from urllib.parse import quote_plus
        text = self._suggest_text
        req = QNetworkRequest(QUrl(str(self.store.config.get("sugestoes_url", "")) + quote_plus(text)))
        reply = self._net.get(req)
        reply.finished.connect(lambda: self._on_suggestions(reply, text))

    def _on_suggestions(self, reply, text: str) -> None:
        reply.deleteLater()
        if reply.error() != QNetworkReply.NetworkError.NoError:
            return
        try:
            data = json.loads(bytes(reply.readAll()).decode("utf-8", "replace"))
            items = [str(x) for x in data[1] if str(x).strip().lower() != text.lower()][:4]
        except (ValueError, IndexError, TypeError):
            return
        self._suggestions[text] = items
        if self.palette.edit.text().strip() == text:
            self.palette.refresh()

    def toggle_suggestions(self) -> None:
        on = not self.store.config.get("sugestoes_busca", False)
        self.store.config["sugestoes_busca"] = on
        self.store.save_config()
        self.toast.show_message("Sugestões de busca ligadas." if on else "Sugestões de busca desligadas.")

    # ------------------------------------------------------------------
    # Tela dividida e janela flutuante
    # ------------------------------------------------------------------
    def toggle_split(self) -> None:
        self.close_split() if self.split_tab else self.open_split()

    def open_split(self, tab: Tab | None = None) -> None:
        cur = self.current_tab()
        if tab is None:
            tab = next((t for t in self.mru if t is not cur and t.place == "stack" and t in self.tabs), None)
            tab = tab or next((t for t in self.tabs if t is not cur and t.place == "stack"), None)
        if tab is None or tab is cur:
            self.toast.show_message("Abra outra aba para dividir a tela.")
            return
        if self.split_tab:
            self.close_split()
        self.stack.removeWidget(tab.view)
        self.split_holder.addWidget(tab.view)
        self.split_holder.setCurrentWidget(tab.view)
        self.split_holder.show()
        tab.place = "split"
        self.split_tab = tab
        self._wake(tab)
        half = max(200, self.splitter.width() // 2)
        self.splitter.setSizes([half, half])
        self.sidebar.refresh()

    def close_split(self) -> None:
        tab = self.split_tab
        if tab is None:
            return
        self.split_holder.removeWidget(tab.view)
        self.stack.addWidget(tab.view)
        tab.place = "stack"
        self.split_tab = None
        self.split_holder.hide()
        cur = self.current_tab()
        if cur is not None:
            self.stack.setCurrentWidget(cur.view)
        self.sidebar.refresh()

    def toggle_float(self) -> None:
        floating = next(iter(self.floats), None)
        if floating is not None:
            self.floats[floating].close()
            return
        tab = self.current_tab()
        if tab is None or tab.is_internal():
            self.toast.show_message("Abra uma página (um vídeo, por exemplo) para destacar.")
            return
        nxt = next((t for t in self.mru if t is not tab and t.place == "stack" and t in self.tabs), None)
        nxt = nxt or next((t for t in self.tabs if t is not tab and t.place == "stack"), None)
        if nxt is None:
            nxt = self.new_tab(switch=False)
            if nxt is None:
                return
        self.switch_to(nxt)
        self.stack.removeWidget(tab.view)
        tab.place = "float"
        window = FloatWindow(self, tab)
        self.floats[tab] = window
        screen = self.screen().availableGeometry() if self.screen() else None
        if screen is not None:
            window.move(screen.right() - window.width() - 24, screen.bottom() - window.height() - 24)
        window.show()
        self.sidebar.refresh()

    def _unfloat(self, tab: Tab | None) -> None:
        if tab is None or tab not in self.floats:
            return
        window = self.floats.pop(tab)
        tab.view.setParent(None)
        self.stack.addWidget(tab.view)
        tab.place = "stack"
        window.tab = None
        cur = self.current_tab()
        if cur is not None:
            self.stack.setCurrentWidget(cur.view)
        self.sidebar.refresh()

    # ------------------------------------------------------------------
    # Mouse (botões voltar/avançar) e gesto de deslizar no touchpad
    # ------------------------------------------------------------------
    def eventFilter(self, obj, event) -> bool:
        etype = event.type()
        if etype not in (QEvent.Type.MouseButtonPress, QEvent.Type.Wheel):
            return False
        try:
            mine = isinstance(obj, QWidget) and obj.window() is self
        except RuntimeError:
            return False
        if not mine:
            return False
        if etype == QEvent.Type.MouseButtonPress:
            if event.button() == Qt.MouseButton.BackButton:
                self._page_action(QWebEnginePage.WebAction.Back)
                return True
            if event.button() == Qt.MouseButton.ForwardButton:
                self._page_action(QWebEnginePage.WebAction.Forward)
                return True
            return False
        if self.store.config.get("gestos_touchpad", True):
            d = event.pixelDelta() if not event.pixelDelta().isNull() else event.angleDelta()
            if abs(d.x()) > 2 * abs(d.y()) and d.x() != 0:
                self._swipe += d.x()
                self._swipe_timer.start()
                if abs(self._swipe) >= 320:
                    action = QWebEnginePage.WebAction.Back if self._swipe > 0 else QWebEnginePage.WebAction.Forward
                    self._swipe = 0.0
                    self._swipe_timer.stop()
                    self._page_action(action)
        return False

    # ------------------------------------------------------------------
    # Buscar na página, zoom e PDF
    # ------------------------------------------------------------------
    def _top_offset(self) -> int:
        return self.focus_bar.height() if self.focus_bar.isVisible() else 0

    def open_find(self) -> None:
        tab = self.current_tab()
        if tab is None or self._screen_open():
            return
        self.find_bar.open(self._top_offset())
        if self.find_bar.edit.text():
            self._find(self.find_bar.edit.text(), False)

    def close_find(self) -> None:
        if self.find_bar.isVisible():
            self.find_bar.hide()
            tab = self.current_tab()
            if tab:
                tab.page.findText("")
            self._focus_page()

    def _find(self, text: str, backward: bool) -> None:
        tab = self.current_tab()
        if tab is None:
            return
        if not text:
            tab.page.findText("")
            self.find_bar.set_result(0, 0)
            return
        if backward:
            tab.page.findText(text, QWebEnginePage.FindFlag.FindBackward)
        else:
            tab.page.findText(text)

    def _on_find_result(self, tab: Tab, result) -> None:
        if tab is self.current_tab():
            self.find_bar.set_result(result.activeMatch(), result.numberOfMatches())

    def zoom(self, delta: float | None) -> None:
        tab = self.current_tab()
        if tab is None:
            return
        factor = 1.0 if delta is None else min(3.0, max(0.3, round(tab.view.zoomFactor() + delta, 2)))
        tab.view.setZoomFactor(factor)
        self.toast.show_message(f"Zoom {round(factor * 100)}%", 1200)

    def save_pdf(self) -> None:
        tab = self.current_tab()
        if tab is None or tab.is_internal():
            self.toast.show_message("Abra uma página para salvar em PDF.")
            return
        name = unique_name(set(), (tab.page.title() or "pagina")[:80]) + ".pdf"
        default = str(self._downloads_dir() / name)
        path, _ = QFileDialog.getSaveFileName(self, "Salvar em PDF", default, "PDF (*.pdf)")
        if path:
            self.save_pdf_to(path)

    def save_pdf_to(self, path: str) -> None:
        tab = self.current_tab()
        if tab is not None:
            tab.page.printToPdf(path)

    def _on_pdf_done(self, path: str, ok: bool) -> None:
        self.toast.show_message(f"PDF salvo: {Path(path).name}" if ok else "Não consegui salvar o PDF.")

    # ------------------------------------------------------------------
    # Downloads
    # ------------------------------------------------------------------
    def _downloads_dir(self) -> Path:
        custom = str(self.store.config.get("pasta_downloads") or "")
        folder = Path(custom) if custom else Path(
            QStandardPaths.writableLocation(QStandardPaths.StandardLocation.DownloadLocation)
            or Path.home() / "Downloads")
        folder.mkdir(parents=True, exist_ok=True)
        return folder

    def _on_download(self, d: QWebEngineDownloadRequest) -> None:
        folder = self._downloads_dir()
        taken = {p.name for p in folder.iterdir()} | {x["nome"] for x in self.downloads if x["estado"] == "baixando"}
        name = unique_name(taken, d.suggestedFileName() or d.downloadFileName() or "download")
        d.setDownloadDirectory(str(folder))
        d.setDownloadFileName(name)
        entry = {"nome": name, "caminho": str(folder / name), "estado": "baixando", "pct": 0, "item": d}
        self.downloads.insert(0, entry)
        d.receivedBytesChanged.connect(lambda: self._download_progress(entry))
        d.isFinishedChanged.connect(lambda: self._download_finished(entry))
        d.accept()
        self.toast.show_message(f"Baixando {name}")
        self.sidebar.refresh_downloads()

    def _download_progress(self, entry: dict) -> None:
        d = entry["item"]
        total = d.totalBytes()
        if total > 0:
            pct = int(d.receivedBytes() * 100 / total)
            if pct != entry["pct"]:
                entry["pct"] = pct
                if self.sidebar.isVisible():
                    self.sidebar.refresh_downloads()

    def _download_finished(self, entry: dict) -> None:
        d = entry["item"]
        if not d.isFinished():
            return
        ok = d.state() == QWebEngineDownloadRequest.DownloadState.DownloadCompleted
        entry["estado"] = "concluido" if ok else "falhou"
        entry["pct"] = 100 if ok else entry["pct"]
        self.toast.show_message(f"{entry['nome']} baixado." if ok else f"O download de {entry['nome']} falhou.")
        self.sidebar.refresh_downloads()

    def open_download(self, index: int) -> None:
        if 0 <= index < len(self.downloads):
            entry = self.downloads[index]
            target = entry["caminho"] if entry["estado"] == "concluido" else str(Path(entry["caminho"]).parent)
            QDesktopServices.openUrl(QUrl.fromLocalFile(target))

    # ------------------------------------------------------------------
    # Bloqueador de anúncios
    # ------------------------------------------------------------------
    def _current_host(self) -> str:
        tab = self.current_tab()
        return "" if tab is None or tab.is_internal() else host_of(tab.page.url().toString())

    def toggle_adblock_here(self) -> None:
        host = self._current_host()
        if not host:
            return
        exceptions = list(self.store.config.get("bloqueio_excecoes", []))
        if host in exceptions:
            exceptions.remove(host)
            message = f"Bloqueador ligado em {host}."
        else:
            exceptions.append(host)
            message = f"Bloqueador desligado em {host}."
        self.store.config["bloqueio_excecoes"] = exceptions
        self.store.save_config()
        self.toast.show_message(message)
        self._page_action(QWebEnginePage.WebAction.Reload)

    # ------------------------------------------------------------------
    # Atualizações
    # ------------------------------------------------------------------
    def _on_update_available(self, version: str, auto: bool) -> None:
        self._pending_update = (version, auto)
        if not self.session and not self._screen_open():
            self.update_banner.offer(version, auto)
        # Durante uma sessão de foco o aviso espera: aparece depois do Reflect.

    def _offer_pending_update(self) -> None:
        if self._pending_update and not self.session and not self.update_banner.isVisible():
            self.update_banner.offer(*self._pending_update)

    def _start_update(self) -> None:
        version, auto = self._pending_update or ("", False)
        if auto:
            self.update_banner.busy("Preparando a atualização…")
        else:
            self.update_banner.hide()
            self.toast.show_message("Abrindo o download no seu navegador.")
        self.updater.start()

    def _dismiss_update(self) -> None:
        self.update_banner.hide()
        self._focus_page()

    def _on_installing(self) -> None:
        self.update_banner.busy("Instalando. O MODO vai fechar e abrir de novo em instantes.")
        QTimer.singleShot(1500, QApplication.instance().quit)

    # ------------------------------------------------------------------
    # Easter egg: Ctrl+1 (⌘1 no Mac) mostra um coala brincando num galho
    # ------------------------------------------------------------------
    KOALA_W, KOALA_H = 380, 460

    def show_koala(self) -> None:
        if self._screen_open():
            return
        if self.koala is None:
            self.koala = QWebEngineView(self.container)
            self.koala.setPage(_KoalaPage(self.profile, self.hide_koala, self.koala))
            self.koala.setFixedSize(self.KOALA_W, self.KOALA_H)
            path = QPainterPath()
            path.addRoundedRect(QRectF(0, 0, self.KOALA_W, self.KOALA_H), 20, 20)
            self.koala.setMask(QRegion(path.toFillPolygon().toPolygon()))
        self.koala.page().setHtml(koala_html(self.theme, self._koala_count), QUrl(f"{INTERNAL}/coala"))
        self._koala_count = (self._koala_count + 1) % len(FRASES_COALA)
        self._place_koala()
        self.koala.show()
        self.koala.raise_()
        self.toast.raise_()
        self._koala_timer.start()

    def _place_koala(self) -> None:
        c = self.container
        self.koala.move((c.width() - self.KOALA_W) // 2, max(0, (c.height() - self.KOALA_H) // 2))

    def hide_koala(self) -> None:
        self._koala_timer.stop()
        if self.koala is not None and self.koala.isVisible():
            self.koala.hide()
            self._focus_page()

    # ------------------------------------------------------------------
    # Tema: claro de dia, mais quente à noite, escuro se o sistema estiver escuro
    # ------------------------------------------------------------------
    @staticmethod
    def _system_dark() -> bool:
        hints = QGuiApplication.styleHints()
        scheme = getattr(hints, "colorScheme", None)
        return scheme is not None and scheme() == Qt.ColorScheme.Dark

    def apply_theme(self) -> None:
        name = pick_palette(str(self.store.config.get("tema", "auto")), self._system_dark(),
                            datetime.now().hour)
        if name == self.theme:
            return
        self.theme = name
        QApplication.instance().setStyleSheet(build_style(name))
        if hasattr(self, "enter_screen"):
            ink = PALETTES[name]["fg"]
            self.enter_screen.set_ink(ink)
            self.reflect_screen.set_ink(ink)
        for tab in self.tabs:
            if tab.is_internal() and tab.page.title() == "Nova aba":
                self.show_new_tab(tab.page)

    # ------------------------------------------------------------------
    # Arquivamento automático de abas paradas
    # ------------------------------------------------------------------
    def _sleep_idle_tabs(self) -> None:
        minutes = float(self.store.config.get("dormir_abas_minutos", 15) or 0)
        if minutes <= 0:
            return
        now = time.time()
        for tab in self.tabs:
            if now - tab.last_active > minutes * 60 and not tab.is_sleeping():
                self.sleep_tab(tab)

    def _auto_archive(self) -> None:
        self._sleep_idle_tabs()
        if self.session:
            self._save_active_session()
        limit = float(self.store.config["arquivar_apos_horas"]) * 3600
        now = time.time()
        current = self.current_tab()
        stale = [t for t in self.tabs if t is not current and now - t.last_active > limit]
        for t in stale:
            if not t.is_internal():
                self.store.add_read_later(t.page.url().toString(), t.page.title())
            self.close_tab(t)
        if stale:
            self.toast.show_message(f"{len(stale)} aba(s) parada(s) foram para “Ler depois”.")

    # ------------------------------------------------------------------
    # Barra de comandos
    # ------------------------------------------------------------------
    def _palette_entries(self, text: str):
        t = text.strip()
        session_label = "Sair do modo foco" if self.session else "Entrar no modo foco"
        commands = [
            ("Nova aba", "Ctrl+T", lambda: self.new_tab()),
            ("Fechar aba", "Ctrl+W", lambda: self.close_tab(self.current_tab())),
            (session_label, "Ctrl+Shift+F", self.toggle_session),
            ("Guardar página para ler depois", "Ctrl+D", self.save_current_for_later),
            ("Modo leitura", "Alt+R", self.toggle_reader),
            ("Mostrar abas", "Ctrl+B", self.toggle_sidebar_pin),
            ("Voltar", "Alt+←", lambda: self._page_action(QWebEnginePage.WebAction.Back)),
            ("Avançar", "Alt+→", lambda: self._page_action(QWebEnginePage.WebAction.Forward)),
            ("Recarregar", "Ctrl+R", lambda: self._page_action(QWebEnginePage.WebAction.Reload)),
            ("Fechar abas duplicadas", "", self.close_duplicates),
            ("Reabrir aba fechada", "Ctrl+Shift+T", self.reopen_tab),
            ("Buscar na página", "Ctrl+F", self.open_find),
            ("Aumentar zoom", "Ctrl +", lambda: self.zoom(0.1)),
            ("Diminuir zoom", "Ctrl −", lambda: self.zoom(-0.1)),
            ("Tamanho normal", "Ctrl+0", lambda: self.zoom(None)),
            ("Salvar página em PDF", "Ctrl+P", self.save_pdf),
            ("Sua semana", "Ctrl+Shift+S", self.show_week),
            ("Fazer uma pausa", "5 min", self.start_break),
            ("Downloads", "", lambda: (setattr(self, "sidebar_pinned", True), self._show_sidebar())),
            ("Abrir pasta de downloads", "", lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(self._downloads_dir())))),
            (("Ligar" if self._current_host() in self.store.config.get("bloqueio_excecoes", []) else "Desligar")
             + " bloqueador de anúncios neste site", self._current_host(), self.toggle_adblock_here),
            ("Limpar histórico", "", lambda: (self.store.clear_history(), self.toast.show_message("Histórico apagado."))),
            ("Tela cheia", "F11", self.toggle_fullscreen),
            ("Fechar a divisão de tela" if self.split_tab else "Dividir a tela com a aba anterior", "Ctrl+Shift+D",
             self.toggle_split),
            ("Voltar a aba flutuante para a janela" if self.floats else "Destacar aba em janela flutuante",
             "Ctrl+Shift+P", self.toggle_float),
            ("Aba anterior (por uso)", "Ctrl+Tab", self.switch_recent),
            ("Fazer as outras abas dormirem", "libera memória",
             lambda: self.toast.show_message(f"{sum(self.sleep_tab(t) for t in list(self.tabs))} aba(s) dormindo.")),
            (("Desligar" if self.store.config.get("sugestoes_busca") else "Ligar") + " sugestões de busca",
             "envia o que você digita ao buscador", self.toggle_suggestions),
            (f"Atualizar o MODO para {self._pending_update[0]}" if self._pending_update
             else "Procurar atualizações", f"versão {__version__}",
             self._start_update if self._pending_update else lambda: self.updater.check(force=True)),
            ("Plugins e extensões", "Ctrl+Shift+E", self.show_plugins),
            ("Enviar sugestão", "conte o que achou", self.show_feedback),
            ("Ver a apresentação", "Entrar, Focar, Refletir", self.show_tour),
            ("Trazer favoritos e senhas do Chrome", "importar", self.show_import),
            ("Favoritos", "seus lugares de sempre", self.show_favorites),
            ("Adicionar aos favoritos", "esta página", self.add_current_to_favorites),
            ("Preencher senha", "Ctrl+Shift+L", self.fill_password),
            ("Resumir a página", "Alt+S", self.summarize_page),
            ("Marcar o texto selecionado", "Ctrl+Shift+H", self.mark_selection),
            ("Marcações", "trechos que você marcou", self.show_highlights),
            ("Guardar as abas como grupo", "Ctrl+Shift+G", self.save_tabs_as_group),
            ("Nova janela privada", "Ctrl+Shift+N", lambda: self.open_window(private=True)),
            ("Novo perfil", "trabalho, pessoal…", self.new_profile),
            (("Desligar" if self.store.config.get("resumo_ia") else "Ligar") + " resumo com IA",
             "envia o texto da página ao Claude", self.toggle_ai_summary),
            ("Abrir configurações", "", lambda: QDesktopServices.openUrl(
                QUrl.fromLocalFile(str(self.store.config_path)))),
        ]
        cur = self.current_tab()
        if self.vault is not None and cur is not None and not cur.is_internal():
            for login in self.vault.logins_for(cur.page.url().host()):
                commands.append((f"Preencher senha: {login['usuario'] or login['site']}", login["site"],
                                 lambda i=login["id"]: self.fill_password(i)))
        for g in self.store.groups():
            commands.append((f"Abrir grupo: {g['nome']}", f"{len(g.get('abas', []))} aba(s)",
                             lambda n=g["nome"]: self.open_group(n)))
        if self.profile_name or self.private:
            commands.append(("Abrir perfil: Principal", "nova janela", lambda: self.open_window()))
        for prof in list_profiles():
            if prof["nome"] != self.profile_name:
                commands.append((f"Abrir perfil: {prof['nome']}", "nova janela",
                                 lambda f=prof["pasta"]: self.open_profile(f)))
        for plugin in self.active_plugins():
            for c in plugin.comandos:
                commands.append((c["nome"], plugin.nome, lambda c=c: self._run_plugin_command(c)))
        for e in self.installed_extensions():
            if e.isEnabled() and e.actionPopupUrl().isValid() and not e.actionPopupUrl().isEmpty():
                commands.append((f"Extensão: {e.name()}", "abrir", lambda i=e.id(): self.open_extension_popup(i)))
        tabs = [(f"Ir para: {tab.title()}", "aba", lambda tab=tab: self.switch_to(tab)) for tab in self.tabs]
        later = [(f"Ler depois: {i.get('titulo') or i['url']}", "",
                  lambda u=i["url"]: self.open_read_later(u)) for i in reversed(self.store.read_later)]

        favorites = [(f"Favorito: {f['titulo']}", f.get("pasta", ""), lambda u=f["url"]: self.open_text(u), f["url"])
                     for f in self.store.search_favorites(t, 5)]
        history = [(f"Histórico: {h.get('titulo') or h['url']}", host_of(h["url"]),
                    lambda u=h["url"]: self.open_text(u), h["url"]) for h in self.store.search_history(t, 6)]
        self._want_suggestions(t)
        suggestions = [(f"Buscar: {q}", "sugestão", lambda q=q: self.open_text(q))
                       for q in self._suggestions.get(t, [])]
        entries = filter_entries(t, commands + tabs + later) + favorites + history + suggestions
        if t:
            shortcuts = self.store.config.get("atalhos_busca", {})
            target = to_url(t, self.store.config["busca"], shortcuts)
            via = shortcut_url(t, shortcuts)
            hint = f"busca em {host_of(via)}" if via else "Enter"
            looks_like_site = target is not None and not target.startswith(self.store.config["busca"]) and not via
            entries.insert(0, (f"Abrir “{t}”", hint, lambda: self.open_text(t), target if looks_like_site else None))
            if len(self.tabs) < self.max_tabs():
                entries.insert(1, (f"Abrir “{t}” em nova aba", "", lambda: self.open_text(t, new=True)))
            result = evaluate(t)
            if result is not None:
                entries.insert(0, (f"= {result}", "Enter copia o resultado", lambda r=result: self._copy(r)))
        return entries

    def _copy(self, text: str) -> None:
        QApplication.clipboard().setText(text)
        self.toast.show_message(f"{text} copiado.")

    # ------------------------------------------------------------------
    def closeEvent(self, event) -> None:
        QApplication.instance().removeEventFilter(self)
        try:
            self.profile.downloadRequested.disconnect(self._on_download)
        except TypeError:
            pass
        self.profile.setUrlRequestInterceptor(None)
        if self.ext_manager is not None:
            for signal, slot in ((self.ext_manager.installFinished, self._on_extension_installed),
                                 (self.ext_manager.uninstallFinished, self._on_extension_changed)):
                try:
                    signal.disconnect(slot)
                except TypeError:
                    pass
        for view in self._popups:
            view.close()
        for window in list(self.floats.values()):
            window.tab = None
            window.close()
        self._save_tabs()
        if self.session:
            self._save_active_session()  # na próxima abertura, o MODO oferece continuar
        elif self._pending_summary is not None:
            self.store.log_session(self._pending_summary)
        super().closeEvent(event)
        _WINDOWS.discard(self)
        if self.private:
            shutil.rmtree(self.store.dir, ignore_errors=True)
