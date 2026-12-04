"""Componentes da interface: barra lateral, barra de comandos, aviso e as telas Enter e Reflect."""

from typing import Callable

from PyQt6.QtCore import QByteArray, QEasingCurve, QEvent, QPoint, QPropertyAnimation, Qt, QTimer
try:
    from PyQt6.QtSvgWidgets import QSvgWidget
except ImportError:  # sem o módulo de SVG, fica só o nome
    QSvgWidget = None
from PyQt6.QtWidgets import (
    QButtonGroup, QFrame, QGraphicsOpacityEffect, QHBoxLayout, QLabel, QLayout, QLineEdit, QListWidget,
    QListWidgetItem, QProgressBar, QPushButton, QToolButton, QVBoxLayout, QWidget,
)

from . import PRINCIPIO, TAGLINE
from .logo import SELO, TINTA, mark_svg
from .util import fmt_duration, normalize, parse_sites

Entry = tuple  # (texto, dica à direita, ação[, endereço para carregar antes do clique])

ANIMATE = {"on": True}  # a janela liga/desliga conforme "animacoes" no config.json


def fade_in(widget: QWidget, ms: int = 140) -> None:
    """Surge suave (opacidade 0 -> 1)."""
    if not ANIMATE["on"]:
        return
    effect = QGraphicsOpacityEffect(widget)
    widget.setGraphicsEffect(effect)
    anim = QPropertyAnimation(effect, b"opacity", widget)
    anim.setDuration(ms)
    anim.setStartValue(0.0)
    anim.setEndValue(1.0)
    anim.setEasingCurve(QEasingCurve.Type.OutCubic)
    anim.finished.connect(lambda: widget.setGraphicsEffect(None))
    anim.start(QPropertyAnimation.DeletionPolicy.DeleteWhenStopped)


def slide_in(widget: QWidget, start: QPoint, end: QPoint, ms: int = 170) -> None:
    if not ANIMATE["on"]:
        widget.move(end)
        return
    anim = QPropertyAnimation(widget, b"pos", widget)
    anim.setDuration(ms)
    anim.setStartValue(start)
    anim.setEndValue(end)
    anim.setEasingCurve(QEasingCurve.Type.OutCubic)
    anim.start(QPropertyAnimation.DeletionPolicy.DeleteWhenStopped)


# ---------------------------------------------------------------------------
# Aviso rápido (toast)
# ---------------------------------------------------------------------------
class Toast(QLabel):
    def __init__(self, parent: QWidget):
        super().__init__(parent)
        self.setObjectName("toast")
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.hide()
        self._timer = QTimer(self, singleShot=True, timeout=self.hide)

    def show_message(self, text: str, ms: int = 3200) -> None:
        self.setText(text)
        self.adjustSize()
        p = self.parentWidget()
        self.move((p.width() - self.width()) // 2, p.height() - self.height() - 32)
        was_visible = self.isVisible()
        self.show()
        self.raise_()
        if not was_visible:
            fade_in(self)
        self._timer.start(ms)


# ---------------------------------------------------------------------------
# Aviso de atualização (canto inferior direito)
# ---------------------------------------------------------------------------
class UpdateBanner(QFrame):
    def __init__(self, parent: QWidget, on_update: Callable[[], None], on_later: Callable[[], None]):
        super().__init__(parent)
        self.setObjectName("updateBar")
        lay = QHBoxLayout(self)
        lay.setContentsMargins(16, 10, 10, 10)
        lay.setSpacing(8)
        self.label = QLabel()
        self.go = QPushButton("Atualizar", objectName="primary")
        self.go.setCursor(Qt.CursorShape.PointingHandCursor)
        self.go.clicked.connect(on_update)
        self.later = QPushButton("Agora não", objectName="quiet")
        self.later.clicked.connect(on_later)
        lay.addWidget(self.label, 1)
        lay.addWidget(self.go)
        lay.addWidget(self.later)
        self.hide()

    def offer(self, version: str, auto: bool) -> None:
        self.label.setText(f"MODO {version} está disponível.")
        self.go.setText("Atualizar" if auto else "Baixar")
        self.go.show()
        self.later.show()
        self.later.setText("Agora não")
        self._show()

    def ask(self, text: str, yes: str, no: str) -> None:
        self.label.setText(text)
        self.go.setText(yes)
        self.later.setText(no)
        self.go.show()
        self.later.show()
        self._show()

    def busy(self, text: str) -> None:
        self.label.setText(text)
        self.go.hide()
        self.later.hide()
        self._show()

    def error(self, text: str) -> None:
        self.label.setText(text)
        self.go.hide()
        self.later.setText("Fechar")
        self.later.show()
        self._show()

    def _show(self) -> None:
        self.adjustSize()
        self.place()
        self.show()
        self.raise_()

    def place(self) -> None:
        p = self.parentWidget()
        w = min(max(self.sizeHint().width(), 360), p.width() - 32)
        self.resize(w, self.sizeHint().height())
        self.move(p.width() - w - 16, p.height() - self.height() - 16)


# ---------------------------------------------------------------------------
# Buscar na página (Ctrl+F)
# ---------------------------------------------------------------------------
class FindBar(QFrame):
    def __init__(self, parent: QWidget, on_find: Callable[[str, bool], None], on_close: Callable[[], None]):
        super().__init__(parent)
        self.setObjectName("findBar")
        self.on_find, self.on_close = on_find, on_close
        lay = QHBoxLayout(self)
        lay.setContentsMargins(12, 6, 6, 6)
        lay.setSpacing(4)
        self.edit = QLineEdit(placeholderText="Buscar na página")
        self.edit.setMinimumWidth(220)
        self.edit.textChanged.connect(lambda t: self.on_find(t, False))
        self.edit.installEventFilter(self)
        self.count = QLabel(objectName="muted")
        self.count.setMinimumWidth(54)
        prev = QToolButton(text="↑", objectName="tabClose")
        prev.setToolTip("Anterior (Shift+Enter)")
        prev.clicked.connect(lambda: self.on_find(self.edit.text(), True))
        nxt = QToolButton(text="↓", objectName="tabClose")
        nxt.setToolTip("Próxima (Enter)")
        nxt.clicked.connect(lambda: self.on_find(self.edit.text(), False))
        close = QToolButton(text="×", objectName="tabClose")
        close.setToolTip("Fechar (Esc)")
        close.clicked.connect(self.on_close)
        for wdg in (self.edit, self.count, prev, nxt, close):
            lay.addWidget(wdg)
        self.hide()

    def open(self, top: int) -> None:
        self.adjustSize()
        p = self.parentWidget()
        self.move(p.width() - self.width() - 16, top + 12)
        self.show()
        self.raise_()
        self.edit.setFocus()
        self.edit.selectAll()

    def set_result(self, active: int, total: int) -> None:
        if not self.edit.text():
            self.count.setText("")
        else:
            self.count.setText(f"{active}/{total}" if total else "nada")

    def eventFilter(self, obj, event) -> bool:
        if obj is self.edit and event.type() == QEvent.Type.KeyPress:
            if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
                backward = bool(event.modifiers() & Qt.KeyboardModifier.ShiftModifier)
                self.on_find(self.edit.text(), backward)
                return True
            if event.key() == Qt.Key.Key_Escape:
                self.on_close()
                return True
        return super().eventFilter(obj, event)


# ---------------------------------------------------------------------------
# Barra lateral (abas + ler depois)
# ---------------------------------------------------------------------------
class _TabRow(QWidget):
    def __init__(self, title: str, on_close: Callable[[], None], width: int, icon=None, note: str = ""):
        super().__init__()
        lay = QHBoxLayout(self)
        lay.setContentsMargins(10, 6, 4, 6)
        lay.setSpacing(8)
        mark = QLabel()
        mark.setFixedSize(16, 16)
        mark.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        if icon is not None:
            mark.setPixmap(icon.pixmap(16, 16))
        else:
            mark.setObjectName("tabDot")
        lay.addWidget(mark)
        label = QLabel(objectName="tabTitleSleeping" if note else "")
        text = f"{title}  ·  {note}" if note else title
        label.setText(label.fontMetrics().elidedText(text, Qt.TextElideMode.ElideRight, width - 80))
        label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        close = QToolButton(text="×", objectName="tabClose")
        close.setCursor(Qt.CursorShape.PointingHandCursor)
        close.clicked.connect(on_close)
        lay.addWidget(label, 1)
        lay.addWidget(close)


class Sidebar(QFrame):
    WIDTH = 260

    def __init__(self, parent: QWidget, win):
        super().__init__(parent)
        self.win = win
        self.setObjectName("sidebar")
        self.setFixedWidth(self.WIDTH)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(10, 14, 10, 12)
        lay.setSpacing(6)

        self.tabs_title = QLabel(objectName="sideTitle")
        self.tabs = QListWidget()
        self.tabs.itemClicked.connect(self._tab_clicked)
        self.tabs.setMouseTracking(True)
        self.tabs.itemEntered.connect(self._hover_tab)
        self.tabs.viewport().installEventFilter(self)
        self.preview = QLabel(parent, objectName="tabPreview")
        self.preview.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.preview.hide()
        new_tab = QPushButton("+  Nova aba")
        new_tab.clicked.connect(lambda: win.new_tab())

        self.rl_title = QLabel(objectName="sideTitle")
        self.read_later = QListWidget()
        self.read_later.itemClicked.connect(self._rl_clicked)

        self.dl_title = QLabel("Downloads", objectName="sideTitle")
        self.downloads = QListWidget()
        self.downloads.setMaximumHeight(130)
        self.downloads.itemClicked.connect(self._dl_clicked)

        self.session_btn = QPushButton(objectName="primary")
        self.session_btn.clicked.connect(win.toggle_session)
        hint = QLabel("MODO · Ctrl+K comandos · Ctrl+B fixar", objectName="sideHint")

        lay.addWidget(self.tabs_title)
        lay.addWidget(self.tabs, 3)
        lay.addWidget(new_tab)
        lay.addSpacing(14)
        lay.addWidget(self.rl_title)
        lay.addWidget(self.read_later, 2)
        lay.addWidget(self.dl_title)
        lay.addWidget(self.downloads)
        lay.addWidget(self.session_btn)
        lay.addWidget(hint)
        self.hide()

    def refresh(self) -> None:
        win = self.win
        self.tabs.clear()
        current = win.current_tab()
        self.tabs_title.setText(f"Abas  {len(win.tabs)}/{win.store.config['max_abas']}")
        for i, tab in enumerate(win.tabs):
            item = QListWidgetItem()
            item.setData(Qt.ItemDataRole.UserRole, i)
            # Adia a ação: fechar a aba reconstrói esta lista, e o botão não pode
            # ser destruído enquanto ainda trata o próprio clique.
            note = ("ao lado" if tab.place == "split" else "flutuando" if tab.place == "float"
                    else "dormindo" if tab is not current and tab.is_sleeping() else "")
            row = _TabRow(tab.title(), lambda _=False, t=tab: QTimer.singleShot(0, lambda: win.close_tab(t)),
                          self.WIDTH, tab.icon, note)
            item.setSizeHint(row.sizeHint())
            self.tabs.addItem(item)
            self.tabs.setItemWidget(item, row)
            if tab is current:
                item.setSelected(True)

        self.refresh_downloads()

        self.read_later.clear()
        items = win.store.read_later
        self.rl_title.setText(f"Ler depois  {len(items)}")
        for entry in reversed(items):
            item = QListWidgetItem(entry.get("titulo") or entry["url"])
            item.setToolTip(entry["url"])
            item.setData(Qt.ItemDataRole.UserRole, entry["url"])
            self.read_later.addItem(item)

        self.session_btn.setText("Sair do modo foco" if win.session else "Entrar no modo foco")

    def _hover_tab(self, item: QListWidgetItem) -> None:
        idx = item.data(Qt.ItemDataRole.UserRole)
        tabs = self.win.tabs
        tab = tabs[idx] if 0 <= idx < len(tabs) else None
        if tab is None or tab.preview is None or tab is self.win.current_tab():
            self.preview.hide()
            return
        self.preview.setPixmap(tab.preview)
        self.preview.adjustSize()
        rect = self.tabs.visualItemRect(item)
        y = self.tabs.viewport().mapTo(self.parentWidget(), rect.topLeft()).y()
        y = max(8, min(y, self.parentWidget().height() - self.preview.height() - 8))
        self.preview.move(self.WIDTH + 10, y)
        self.preview.show()
        self.preview.raise_()

    def eventFilter(self, obj, event) -> bool:
        if obj is self.tabs.viewport() and event.type() == QEvent.Type.Leave:
            self.preview.hide()
        return super().eventFilter(obj, event)

    def hideEvent(self, event) -> None:
        self.preview.hide()
        super().hideEvent(event)

    def refresh_downloads(self) -> None:
        downloads = self.win.downloads[:6]
        self.dl_title.setVisible(bool(downloads))
        self.downloads.setVisible(bool(downloads))
        self.downloads.clear()
        for i, d in enumerate(downloads):
            if d["estado"] == "baixando":
                text = f"{d['nome']}  ·  {d['pct']}%"
            elif d["estado"] == "concluido":
                text = d["nome"]
            else:
                text = f"{d['nome']}  ·  falhou"
            item = QListWidgetItem(text)
            item.setToolTip(d["caminho"])
            item.setData(Qt.ItemDataRole.UserRole, i)
            self.downloads.addItem(item)

    def _dl_clicked(self, item: QListWidgetItem) -> None:
        idx = item.data(Qt.ItemDataRole.UserRole)
        QTimer.singleShot(0, lambda: self.win.open_download(idx))

    def _tab_clicked(self, item: QListWidgetItem) -> None:
        idx = item.data(Qt.ItemDataRole.UserRole)
        if 0 <= idx < len(self.win.tabs):
            tab = self.win.tabs[idx]
            QTimer.singleShot(0, lambda: self.win.switch_to(tab))

    def _rl_clicked(self, item: QListWidgetItem) -> None:
        url = item.data(Qt.ItemDataRole.UserRole)
        QTimer.singleShot(0, lambda: self.win.open_read_later(url))


# ---------------------------------------------------------------------------
# Barra de comandos (Ctrl+K)
# ---------------------------------------------------------------------------
class CommandPalette(QFrame):
    def __init__(self, parent: QWidget, build_entries: Callable[[str], list[Entry]],
                 completer: Callable[[str], str | None] | None = None,
                 on_highlight: Callable[[str | None], None] | None = None):
        super().__init__(parent)
        self.setObjectName("palette")
        self.build_entries = build_entries
        self.completer = completer
        self.on_highlight = on_highlight
        self.entries: list[Entry] = []
        self._typed_len = 0

        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 8)
        lay.setSpacing(4)
        self.edit = QLineEdit(placeholderText="Digite um endereço, uma busca ou um comando")
        self.list = QListWidget()
        self.list.setMaximumHeight(340)
        lay.addWidget(self.edit)
        lay.addWidget(self.list)

        self.edit.textChanged.connect(self._populate)
        self.edit.textEdited.connect(self._complete)
        self.edit.installEventFilter(self)
        self.list.currentRowChanged.connect(self._highlight)
        self.list.itemActivated.connect(lambda _: self._run())
        self.list.itemClicked.connect(lambda _: self._run())
        self.hide()

    def open(self, prefill: str = "") -> None:
        p = self.parentWidget()
        width = min(600, p.width() - 40)
        self.setFixedWidth(width)
        self.move((p.width() - width) // 2, 72)
        self._typed_len = len(prefill)
        self.edit.setText(prefill)
        self._populate(prefill)
        was_visible = self.isVisible()
        self.show()
        self.raise_()
        if not was_visible:
            fade_in(self)
        self.edit.setFocus()
        self.edit.selectAll()

    def _complete(self, text: str) -> None:
        """Completa enquanto digita ('git' -> 'github.com'); Tab aceita, continuar digitando ignora."""
        growing = len(text) > self._typed_len
        self._typed_len = len(text)
        if not growing or self.completer is None or self.edit.cursorPosition() != len(text):
            return
        full = self.completer(text)
        if full and full.lower().startswith(text.lower()) and len(full) > len(text):
            self.edit.blockSignals(True)
            self.edit.setText(text + full[len(text):])
            self.edit.setSelection(len(text), len(full) - len(text))
            self.edit.blockSignals(False)
            self._populate(self.edit.text())

    def refresh(self) -> None:
        """Monta a lista de novo (ex.: chegaram sugestões de busca) mantendo o que foi digitado."""
        if self.isVisible():
            row = self.list.currentRow()
            self._populate(self.edit.text())
            if 0 <= row < self.list.count():
                self.list.setCurrentRow(row)

    def _highlight(self, row: int) -> None:
        if self.on_highlight is not None and self.isVisible():
            entry = self.entries[row] if 0 <= row < len(self.entries) else None
            self.on_highlight(entry[3] if entry is not None and len(entry) > 3 else None)

    def _populate(self, text: str) -> None:
        self.entries = self.build_entries(text)
        self.list.clear()
        for entry in self.entries:
            label, hint = entry[0], entry[1]
            self.list.addItem(QListWidgetItem(f"{label}    {hint}" if hint else label))
        if self.entries:
            self.list.setCurrentRow(0)
        self.adjustSize()

    def _run(self) -> None:
        row = self.list.currentRow()
        if 0 <= row < len(self.entries):
            action = self.entries[row][2]
            self.hide()
            action()

    def eventFilter(self, obj, event) -> bool:
        if obj is self.edit and event.type() == QEvent.Type.KeyPress:
            key = event.key()
            if key == Qt.Key.Key_Escape:
                self.hide()
                return True
            if key in (Qt.Key.Key_Down, Qt.Key.Key_Up) and self.list.count():
                step = 1 if key == Qt.Key.Key_Down else -1
                self.list.setCurrentRow((self.list.currentRow() + step) % self.list.count())
                return True
            if key in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
                self._run()
                return True
            if key == Qt.Key.Key_Tab:
                if self.edit.hasSelectedText():  # aceita o que foi completado
                    self.edit.deselect()
                    self.edit.end(False)
                    self._typed_len = len(self.edit.text())
                return True
        return super().eventFilter(obj, event)


def filter_entries(text: str, entries: list[Entry]) -> list[Entry]:
    q = normalize(text.strip())
    if not q:
        return entries
    return [e for e in entries if q in normalize(e[0])]


# ---------------------------------------------------------------------------
# Telas inteiras: Enter (começo da sessão) e Reflect (fim da sessão)
# ---------------------------------------------------------------------------
def _clear(layout: QLayout) -> None:
    while layout.count():
        item = layout.takeAt(0)
        if item.widget():
            item.widget().deleteLater()
        elif item.layout():
            _clear(item.layout())


class _Screen(QFrame):
    """Cobre a janela com uma coluna central e silenciosa."""

    def __init__(self, parent: QWidget, footer: str):
        super().__init__(parent)
        self.setObjectName("screen")
        outer = QVBoxLayout(self)
        outer.setContentsMargins(24, 28, 24, 28)
        self.mark = None
        if QSvgWidget is not None:
            self.mark = QSvgWidget()
            self.mark.setFixedSize(52, 52)
            self.set_ink(TINTA)
            outer.addWidget(self.mark, 0, Qt.AlignmentFlag.AlignHCenter)
            outer.addSpacing(8)
        brand = QLabel("MODO", objectName="brand", alignment=Qt.AlignmentFlag.AlignCenter)
        outer.addWidget(brand)
        outer.addStretch(1)
        row = QHBoxLayout()
        row.addStretch(1)
        column = QWidget()
        column.setMaximumWidth(480)
        column.setMinimumWidth(320)
        self.col = QVBoxLayout(column)
        self.col.setContentsMargins(0, 0, 0, 0)
        self.col.setSpacing(10)
        row.addWidget(column, 4)
        row.addStretch(1)
        outer.addLayout(row)
        outer.addStretch(1)
        foot = QLabel(footer, objectName="principle", alignment=Qt.AlignmentFlag.AlignCenter)
        foot.setWordWrap(True)
        outer.addWidget(foot)
        self.hide()

    def set_ink(self, ink: str) -> None:
        """Redesenha o símbolo na cor do tema atual."""
        if self.mark is not None:
            self.mark.load(QByteArray(mark_svg(ink, SELO).encode("utf-8")))

    def cover(self) -> None:
        self.setGeometry(self.parentWidget().rect())
        self.show()
        self.raise_()

    def _title(self, eyebrow: str, title: str) -> None:
        self.col.addWidget(QLabel(eyebrow, objectName="eyebrow"))
        t = QLabel(title, objectName="screenTitle")
        t.setWordWrap(True)
        self.col.addWidget(t)


class EnterScreen(_Screen):
    """Enter: a sessão começa com uma intenção."""

    def __init__(self, parent: QWidget, on_enter: Callable[[str, int, list], None], on_cancel: Callable[[], None]):
        super().__init__(parent, TAGLINE)
        self.on_enter, self.on_cancel = on_enter, on_cancel
        self.recents: list[dict] = []

        self._title("ENTER", "Qual é a sua intenção agora?")
        self.recent_row = QHBoxLayout()
        self.recent_row.setSpacing(6)
        self.col.addLayout(self.recent_row)
        self.col.addSpacing(8)
        self.edit = QLineEdit(placeholderText="Terminar o relatório")
        self.edit.returnPressed.connect(self._submit)
        self.edit.textChanged.connect(lambda _: self.error.setText(""))
        self.col.addWidget(self.edit)
        self.error = QLabel(objectName="error")
        self.col.addWidget(self.error)

        self.col.addWidget(QLabel("Por quanto tempo?", objectName="muted"))
        row = QHBoxLayout()
        self.group = QButtonGroup(self)
        for minutes in (25, 50, 90):
            b = QPushButton(f"{minutes} min", objectName="choice", checkable=True)
            b.setProperty("minutes", minutes)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            self.group.addButton(b)
            row.addWidget(b)
            if minutes == 50:
                b.setChecked(True)
        row.addStretch(1)
        self.col.addLayout(row)

        self.col.addWidget(QLabel("Como proteger o foco?", objectName="muted"))
        mode_row = QHBoxLayout()
        self.mode = QButtonGroup(self)
        self.mode_avoid = QPushButton("Evitar distrações", objectName="choice", checkable=True)
        self.mode_only = QPushButton("Só estes sites", objectName="choice", checkable=True)
        for b in (self.mode_avoid, self.mode_only):
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            self.mode.addButton(b)
            mode_row.addWidget(b)
        mode_row.addStretch(1)
        self.mode_avoid.setChecked(True)
        self.col.addLayout(mode_row)
        self.sites = QLineEdit(placeholderText="docs.google.com, github.com")
        self.sites.textChanged.connect(lambda _: self.error.setText(""))
        self.sites.returnPressed.connect(self._submit)
        self.sites.hide()
        self.col.addWidget(self.sites)
        self.mode_only.toggled.connect(self._mode_changed)

        self.col.addSpacing(18)
        enter = QPushButton("Entrar", objectName="primary")
        enter.setCursor(Qt.CursorShape.PointingHandCursor)
        enter.clicked.connect(self._submit)
        later = QPushButton("Agora não", objectName="quiet")
        later.clicked.connect(self.cancel)
        self.col.addWidget(enter)
        self.col.addWidget(later)

    def _mode_changed(self, only: bool) -> None:
        self.sites.setVisible(only)
        if only:
            self.sites.setFocus()

    def open(self, recents: list[dict] | None = None) -> None:
        self.edit.clear()
        self.sites.clear()
        self.mode_avoid.setChecked(True)
        self.error.setText("")
        _clear(self.recent_row)
        self.recents = recents or []
        for r in self.recents[:3]:
            text = f"{r.get('intencao', '')} · {int(r.get('minutos', 25))} min"
            b = QPushButton(text, objectName="choice")
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setToolTip("Preencher com esta intenção")
            b.clicked.connect(lambda _=False, it=r: self.fill(it))
            self.recent_row.addWidget(b)
        if self.recents:
            self.recent_row.addStretch(1)
        self.cover()
        self.edit.setFocus()

    def fill(self, r: dict) -> None:
        self.edit.setText(r.get("intencao", ""))
        minutes = int(r.get("minutos", 50))
        for b in self.group.buttons():
            if int(b.property("minutes")) == minutes:
                b.setChecked(True)
        sites = r.get("sites") or []
        (self.mode_only if sites else self.mode_avoid).setChecked(True)
        self.sites.setText(", ".join(sites))

    def cancel(self) -> None:
        self.hide()
        self.on_cancel()

    def _submit(self) -> None:
        intention = self.edit.text().strip()
        if not intention:
            self.error.setText("Escreva sua intenção para entrar.")
            self.edit.setFocus()
            return
        sites = parse_sites(self.sites.text()) if self.mode_only.isChecked() else []
        if self.mode_only.isChecked() and not sites:
            self.error.setText("Escreva pelo menos um site, como docs.google.com.")
            self.sites.setFocus()
            return
        self.hide()
        self.on_enter(intention, int(self.group.checkedButton().property("minutes")), sites)


class ReflectScreen(_Screen):
    """Reflect: um resumo honesto, sem culpa, e uma pergunta."""

    ANSWERS = (("sim", "Sim"), ("em_parte", "Em parte"), ("nao", "Não"))

    def __init__(self, parent: QWidget, on_done: Callable[[str | None, bool], None]):
        super().__init__(parent, PRINCIPIO)
        self.on_done = on_done
        self.answer: str | None = None

    def open(self, s: dict) -> None:
        _clear(self.col)
        self._title("REFLECT", "Sessão concluída." if s["completa"] else "Sessão encerrada.")
        sub = QLabel(f"“{s['intencao']}”  ·  {fmt_duration(s['duracao_s'])} de {s['planejado_min']} min",
                     objectName="muted")
        sub.setWordWrap(True)
        self.col.addWidget(sub)
        self.col.addSpacing(16)

        self.col.addWidget(QLabel("Onde o tempo foi", objectName="muted"))
        sites = s["sites"]
        if not sites:
            self.col.addWidget(QLabel("Nenhum site visitado.", objectName="siteName"))
        top = max((sec for _, sec in sites), default=1) or 1
        for host, sec in sites:
            row = QHBoxLayout()
            name = QLabel(objectName="siteName")
            name.setFixedWidth(170)
            name.setText(name.fontMetrics().elidedText(host, Qt.TextElideMode.ElideRight, 166))
            bar = QProgressBar(objectName="siteBar", textVisible=False)
            bar.setRange(0, int(top))
            bar.setValue(int(sec))
            bar.setFixedHeight(6)
            when = QLabel(fmt_duration(sec), objectName="siteTime")
            when.setFixedWidth(78)
            when.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            row.addWidget(name)
            row.addWidget(bar, 1)
            row.addWidget(when)
            self.col.addLayout(row)

        self.col.addSpacing(10)
        n = s["distracoes_evitadas"]
        self.col.addWidget(QLabel(f"{n} distração evitada" if n == 1 else f"{n} distrações evitadas",
                                  objectName="siteName"))
        ads = int(s.get("anuncios_bloqueados", 0))
        if ads:
            self.col.addWidget(QLabel(f"{ads} anúncios e rastreadores bloqueados", objectName="siteName"))
        notes = s["notificacoes"]
        if notes:
            titles = ", ".join(dict.fromkeys(t for t, _ in notes))
            held = QLabel(f"{len(notes)} notificação(ões) guardada(s): {titles}", objectName="siteName")
            held.setWordWrap(True)
            self.col.addWidget(held)

        self.col.addSpacing(22)
        self.col.addWidget(QLabel("Você fez o que pretendia?", objectName="muted"))
        self.answer = None
        row = QHBoxLayout()
        self.answers = QButtonGroup(self)
        for key, label in self.ANSWERS:
            b = QPushButton(label, objectName="choice", checkable=True)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.clicked.connect(lambda _=False, k=key: setattr(self, "answer", k))
            self.answers.addButton(b)
            row.addWidget(b)
        row.addStretch(1)
        self.col.addLayout(row)

        self.col.addSpacing(18)
        go = QPushButton("Continuar", objectName="primary")
        go.setCursor(Qt.CursorShape.PointingHandCursor)
        go.clicked.connect(lambda: self.finish(self.answer))
        pause = QPushButton("Fazer uma pausa de 5 minutos", objectName="choice")
        pause.setCursor(Qt.CursorShape.PointingHandCursor)
        pause.clicked.connect(lambda: self.finish(self.answer, pause=True))
        self.col.addWidget(go)
        self.col.addWidget(pause)
        self.cover()

    def finish(self, answer: str | None, pause: bool = False) -> None:
        self.hide()
        self.on_done(answer, pause)
