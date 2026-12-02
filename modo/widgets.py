"""Componentes da interface: barra lateral, barra de comandos, aviso e as telas Enter e Reflect."""

from typing import Callable

from PyQt6.QtCore import QByteArray, QEvent, Qt, QTimer
try:
    from PyQt6.QtSvgWidgets import QSvgWidget
except ImportError:  # sem o módulo de SVG, fica só o nome
    QSvgWidget = None
from PyQt6.QtWidgets import (
    QButtonGroup, QFrame, QHBoxLayout, QLabel, QLayout, QLineEdit, QListWidget,
    QListWidgetItem, QProgressBar, QPushButton, QToolButton, QVBoxLayout, QWidget,
)

from . import PRINCIPIO, TAGLINE
from .logo import SELO, TINTA, mark_svg
from .util import fmt_duration, normalize

Entry = tuple[str, str, Callable[[], None]]  # (texto, dica à direita, ação)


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
        self.show()
        self.raise_()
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
# Barra lateral (abas + ler depois)
# ---------------------------------------------------------------------------
class _TabRow(QWidget):
    def __init__(self, title: str, on_close: Callable[[], None], width: int):
        super().__init__()
        lay = QHBoxLayout(self)
        lay.setContentsMargins(10, 6, 4, 6)
        label = QLabel()
        label.setText(label.fontMetrics().elidedText(title, Qt.TextElideMode.ElideRight, width - 56))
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
        new_tab = QPushButton("+  Nova aba")
        new_tab.clicked.connect(lambda: win.new_tab())

        self.rl_title = QLabel(objectName="sideTitle")
        self.read_later = QListWidget()
        self.read_later.itemClicked.connect(self._rl_clicked)

        self.session_btn = QPushButton(objectName="primary")
        self.session_btn.clicked.connect(win.toggle_session)
        hint = QLabel("MODO · Ctrl+K comandos · Ctrl+B fixar", objectName="sideHint")

        lay.addWidget(self.tabs_title)
        lay.addWidget(self.tabs, 3)
        lay.addWidget(new_tab)
        lay.addSpacing(14)
        lay.addWidget(self.rl_title)
        lay.addWidget(self.read_later, 2)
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
            row = _TabRow(tab.title(), lambda _=False, t=tab: QTimer.singleShot(0, lambda: win.close_tab(t)),
                          self.WIDTH)
            item.setSizeHint(row.sizeHint())
            self.tabs.addItem(item)
            self.tabs.setItemWidget(item, row)
            if tab is current:
                item.setSelected(True)

        self.read_later.clear()
        items = win.store.read_later
        self.rl_title.setText(f"Ler depois  {len(items)}")
        for entry in reversed(items):
            item = QListWidgetItem(entry.get("titulo") or entry["url"])
            item.setToolTip(entry["url"])
            item.setData(Qt.ItemDataRole.UserRole, entry["url"])
            self.read_later.addItem(item)

        self.session_btn.setText("Sair do modo foco" if win.session else "Entrar no modo foco")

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
    def __init__(self, parent: QWidget, build_entries: Callable[[str], list[Entry]]):
        super().__init__(parent)
        self.setObjectName("palette")
        self.build_entries = build_entries
        self.entries: list[Entry] = []

        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 8)
        lay.setSpacing(4)
        self.edit = QLineEdit(placeholderText="Digite um endereço, uma busca ou um comando")
        self.list = QListWidget()
        self.list.setMaximumHeight(340)
        lay.addWidget(self.edit)
        lay.addWidget(self.list)

        self.edit.textChanged.connect(self._populate)
        self.edit.installEventFilter(self)
        self.list.itemActivated.connect(lambda _: self._run())
        self.list.itemClicked.connect(lambda _: self._run())
        self.hide()

    def open(self, prefill: str = "") -> None:
        p = self.parentWidget()
        width = min(600, p.width() - 40)
        self.setFixedWidth(width)
        self.move((p.width() - width) // 2, 72)
        self.edit.setText(prefill)
        self._populate(prefill)
        self.show()
        self.raise_()
        self.edit.setFocus()
        self.edit.selectAll()

    def _populate(self, text: str) -> None:
        self.entries = self.build_entries(text)
        self.list.clear()
        for label, hint, _ in self.entries:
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

    def __init__(self, parent: QWidget, on_enter: Callable[[str, int], None], on_cancel: Callable[[], None]):
        super().__init__(parent, TAGLINE)
        self.on_enter, self.on_cancel = on_enter, on_cancel

        self._title("ENTER", "Qual é a sua intenção agora?")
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

        self.col.addSpacing(18)
        enter = QPushButton("Entrar", objectName="primary")
        enter.setCursor(Qt.CursorShape.PointingHandCursor)
        enter.clicked.connect(self._submit)
        later = QPushButton("Agora não", objectName="quiet")
        later.clicked.connect(self.cancel)
        self.col.addWidget(enter)
        self.col.addWidget(later)

    def open(self) -> None:
        self.edit.clear()
        self.error.setText("")
        self.cover()
        self.edit.setFocus()

    def cancel(self) -> None:
        self.hide()
        self.on_cancel()

    def _submit(self) -> None:
        intention = self.edit.text().strip()
        if not intention:
            self.error.setText("Escreva sua intenção para entrar.")
            self.edit.setFocus()
            return
        self.hide()
        self.on_enter(intention, int(self.group.checkedButton().property("minutes")))


class ReflectScreen(_Screen):
    """Reflect: um resumo honesto, sem culpa, e uma pergunta."""

    ANSWERS = (("sim", "Sim"), ("em_parte", "Em parte"), ("nao", "Não"))

    def __init__(self, parent: QWidget, on_done: Callable[[str | None], None]):
        super().__init__(parent, PRINCIPIO)
        self.on_done = on_done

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
        notes = s["notificacoes"]
        if notes:
            titles = ", ".join(dict.fromkeys(t for t, _ in notes))
            held = QLabel(f"{len(notes)} notificação(ões) guardada(s): {titles}", objectName="siteName")
            held.setWordWrap(True)
            self.col.addWidget(held)

        self.col.addSpacing(22)
        self.col.addWidget(QLabel("Você fez o que pretendia?", objectName="muted"))
        row = QHBoxLayout()
        for key, label in self.ANSWERS:
            b = QPushButton(label, objectName="choice")
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.clicked.connect(lambda _=False, k=key: self.finish(k))
            row.addWidget(b)
        row.addStretch(1)
        self.col.addLayout(row)
        skip = QPushButton("Continuar sem responder", objectName="quiet")
        skip.clicked.connect(lambda: self.finish(None))
        self.col.addSpacing(6)
        self.col.addWidget(skip)
        self.cover()

    def finish(self, answer: str | None) -> None:
        self.hide()
        self.on_done(answer)
