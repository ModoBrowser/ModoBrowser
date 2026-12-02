"""Janela principal do MODO."""

import sys
import time
from datetime import datetime

from PyQt6.QtCore import QRectF, QTimer, QUrl, QUrlQuery, Qt
from PyQt6.QtGui import QCursor, QDesktopServices, QGuiApplication, QKeySequence, QPainterPath, QRegion, QShortcut
from PyQt6.QtWebEngineCore import QWebEnginePage, QWebEngineProfile
from PyQt6.QtWebEngineWidgets import QWebEngineView
from PyQt6.QtWidgets import (
    QApplication, QFrame, QHBoxLayout, QLabel, QMainWindow, QMessageBox, QProgressBar,
    QStackedWidget, QToolButton, QVBoxLayout, QWidget,
)

from . import __version__
from .config import Store
from .koala import FECHAR as FECHAR_COALA, FRASES as FRASES_COALA, koala_html
from .pages import INTERNAL, block_html, new_tab_html
from .reader import READER_JS
from .session import FocusSession
from .util import fmt_clock, host_of, to_url
from .styles import PALETTES, build_style, pick_palette
from .updater import Updater
from .widgets import (CommandPalette, EnterScreen, ReflectScreen, Sidebar, Toast, UpdateBanner,
                      filter_entries)

INTERNAL_HOST = "modo.local"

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


class Tab:
    def __init__(self, view: QWebEngineView, page: ModoPage):
        self.view = view
        self.page = page
        self.last_active = time.time()

    def title(self) -> str:
        return self.page.title() or self.page.url().toString() or "Nova aba"

    def is_internal(self) -> bool:
        url = self.page.url()
        return url.host() == INTERNAL_HOST or url.scheme() in ("data", "about", "")


# ---------------------------------------------------------------------------
# Janela
# ---------------------------------------------------------------------------
class MainWindow(QMainWindow):
    def __init__(self, start_url: str | None = None):
        super().__init__()
        self.setWindowTitle("MODO")
        self.store = Store()
        self.session: FocusSession | None = None
        self.tabs: list[Tab] = []
        self.sidebar_pinned = False
        self.theme = ""
        self._pending_summary: dict | None = None  # sessão encerrada aguardando o Reflect
        self.apply_theme()

        # O perfil pertence ao aplicativo, para ser destruído depois das páginas.
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.profile = QWebEngineProfile("modo", QApplication.instance())
        try:
            self.profile.setNotificationPresenter(self._present_notification)
        except AttributeError:
            pass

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
        col.addWidget(self.focus_bar)
        col.addWidget(self.session_progress)
        col.addWidget(self.loading)
        col.addWidget(self.stack, 1)

        self.sidebar = Sidebar(self.container, self)
        self.palette = CommandPalette(self.container, self._palette_entries)
        self.enter_screen = EnterScreen(self.container, self._begin_session, self._focus_page)
        self.reflect_screen = ReflectScreen(self.container, self._finish_reflect)
        for screen in (self.enter_screen, self.reflect_screen):
            screen.set_ink(PALETTES[self.theme]["fg"])
        self.toast = Toast(self.container)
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

        self.new_tab(to_url(start_url, self.store.config["busca"]) if start_url else None)

    # ------------------------------------------------------------------
    # Atalhos
    # ------------------------------------------------------------------
    def _setup_shortcuts(self) -> None:
        def sc(keys: str, fn):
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
        sc("Ctrl+Tab", lambda: self._cycle_tab(1))
        sc("Ctrl+Shift+Tab", lambda: self._cycle_tab(-1))
        sc("Esc", self._escape)
        sc("Ctrl+1", self.show_koala)  # easter egg
        if sys.platform == "darwin":
            # No Mac, Ctrl vira ⌘ e ⌘Tab é do sistema: trocar de aba usa ⌃Tab (Meta no Qt).
            sc("Meta+Tab", lambda: self._cycle_tab(1))
            sc("Meta+Shift+Tab", lambda: self._cycle_tab(-1))
            sc("Ctrl+Meta+F", self.toggle_fullscreen)

    def _screen_open(self) -> bool:
        return self.enter_screen.isVisible() or self.reflect_screen.isVisible()

    def _focus_page(self) -> None:
        tab = self.current_tab()
        if tab:
            tab.view.setFocus()

    def _escape(self) -> None:
        if self.koala is not None and self.koala.isVisible():
            self.hide_koala()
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

    def new_tab(self, url: str | None = None, switch: bool = True, home: bool = True) -> Tab | None:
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

        page.titleChanged.connect(lambda _: self._on_title_changed(tab))
        page.urlChanged.connect(lambda u: self._on_url_changed(tab, u))
        page.loadProgress.connect(lambda p: self._on_progress(tab, p))
        page.loadFinished.connect(lambda _: self._on_progress(tab, 100))
        self._connect_permissions(page)

        if url:
            view.setUrl(QUrl(url))
        elif home:
            self.show_new_tab(page)
        if switch:
            self.switch_to(tab)
        else:
            self.sidebar.refresh()
        return tab

    def switch_to(self, tab: Tab) -> None:
        self.stack.setCurrentWidget(tab.view)
        tab.last_active = time.time()
        self.setWindowTitle(f"{tab.title()} · MODO")
        tab.view.setFocus()
        self.sidebar.refresh()

    def close_tab(self, tab: Tab | None) -> None:
        if tab is None:
            return
        if len(self.tabs) == 1:
            self.show_new_tab(tab.page)
            return
        idx = self.tabs.index(tab)
        was_current = tab is self.current_tab()
        self.tabs.remove(tab)
        self.stack.removeWidget(tab.view)
        tab.page.deleteLater()
        tab.view.deleteLater()
        if was_current:
            self.switch_to(self.tabs[min(idx, len(self.tabs) - 1)])
        else:
            self.sidebar.refresh()

    def _cycle_tab(self, step: int) -> None:
        cur = self.current_tab()
        if cur and len(self.tabs) > 1:
            self.switch_to(self.tabs[(self.tabs.index(cur) + step) % len(self.tabs)])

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
            self.setWindowTitle(f"{tab.title()} · MODO")
        if self.sidebar.isVisible():
            self.sidebar.refresh()

    def _on_url_changed(self, tab: Tab, url: QUrl) -> None:
        if url.scheme() in ("http", "https") and url.host() != INTERNAL_HOST:
            tab.page.last_good_url = QUrl(url)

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
        if not tab or tab.is_internal():
            return ""
        return tab.page.url().toString()

    # ------------------------------------------------------------------
    # Navegação
    # ------------------------------------------------------------------
    def open_text(self, text: str, new: bool = False) -> None:
        url = to_url(text, self.store.config["busca"])
        if not url:
            return
        tab = self.current_tab()
        if new or tab is None:
            self.new_tab(url)
        else:
            tab.view.setUrl(QUrl(url))
            tab.view.setFocus()

    def show_new_tab(self, page: QWebEnginePage) -> None:
        s = self.session
        html = new_tab_html(
            s.intention if s else None,
            fmt_clock(s.remaining()) if s else None,
            self.store.read_later,
            theme=self.theme,
            ends_at=s.started + s.duration if s else None,
            mac=sys.platform == "darwin",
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
            self.start_session()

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
        self.sidebar_pinned = False
        self.sidebar.hide()
        self.enter_screen.open()

    def _begin_session(self, intention: str, minutes: int) -> None:
        self.update_banner.hide()
        self.session = FocusSession(intention, minutes)
        self.focus_bar.show()
        self.session_progress.show()
        self._update_focus_bar()
        self.sidebar.refresh()
        for tab in self.tabs:
            if tab.is_internal():
                self.show_new_tab(tab.page)
        self._focus_page()
        self.toast.show_message(f"Modo foco ativado por {minutes} min. Bom trabalho.")

    # Reflect ----------------------------------------------------------
    def end_session(self) -> None:
        if not self.session:
            return
        summary = self.session.summary()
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

    def _finish_reflect(self, answer: str | None) -> None:
        """Guarda a sessão junto com a resposta a 'Você fez o que pretendia?'."""
        if self._pending_summary is not None:
            self._pending_summary["avaliacao"] = answer
            self.store.log_session(self._pending_summary)
            self._pending_summary = None
        self._focus_page()
        self._offer_pending_update()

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
                          ends_at=self.session.started + self.session.duration)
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
        self.sidebar.show()
        self.sidebar.raise_()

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
        if self.update_banner.isVisible():
            self.update_banner.place()
        if self.sidebar.isVisible():
            self.sidebar.setGeometry(0, 0, Sidebar.WIDTH, self.container.height())
        if self.palette.isVisible():
            self.palette.open(self.palette.edit.text())

    def toggle_fullscreen(self) -> None:
        self.showNormal() if self.isFullScreen() else self.showFullScreen()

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
    def _auto_archive(self) -> None:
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
            ("Tela cheia", "F11", self.toggle_fullscreen),
            (f"Atualizar o MODO para {self._pending_update[0]}" if self._pending_update
             else "Procurar atualizações", f"versão {__version__}",
             self._start_update if self._pending_update else lambda: self.updater.check(force=True)),
            ("Abrir configurações", "", lambda: QDesktopServices.openUrl(
                QUrl.fromLocalFile(str(self.store.config_path)))),
        ]
        tabs = [(f"Ir para: {tab.title()}", "aba", lambda tab=tab: self.switch_to(tab)) for tab in self.tabs]
        later = [(f"Ler depois: {i.get('titulo') or i['url']}", "",
                  lambda u=i["url"]: self.open_read_later(u)) for i in reversed(self.store.read_later)]

        entries = filter_entries(t, commands + tabs + later)
        if t:
            entries.insert(0, (f"Abrir “{t}”", "Enter", lambda: self.open_text(t)))
            if len(self.tabs) < self.max_tabs():
                entries.insert(1, (f"Abrir “{t}” em nova aba", "", lambda: self.open_text(t, new=True)))
        return entries

    # ------------------------------------------------------------------
    def closeEvent(self, event) -> None:
        if self.session:
            self.store.log_session(self.session.summary())
        elif self._pending_summary is not None:
            self.store.log_session(self._pending_summary)
        super().closeEvent(event)
