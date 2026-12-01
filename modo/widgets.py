"""Componentes da interface: barra lateral, barra de comandos, aviso e diálogos."""

from datetime import datetime
from html import escape
from typing import Callable

from PyQt6.QtCore import QEvent, Qt, QTimer
from PyQt6.QtWidgets import (
    QButtonGroup, QDialog, QFrame, QHBoxLayout, QLabel, QLineEdit, QListWidget,
    QListWidgetItem, QPushButton, QToolButton, QVBoxLayout, QWidget,
)

from . import PRINCIPIO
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
# Diálogos
# ---------------------------------------------------------------------------
class SessionDialog(QDialog):
    """Pergunta a intenção e a duração antes de começar."""

    def __init__(self, parent: QWidget):
        super().__init__(parent)
        self.setWindowTitle("MODO · Enter")
        self.setMinimumWidth(420)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(28, 24, 28, 24)
        lay.setSpacing(10)

        lay.addWidget(QLabel("ENTER", objectName="eyebrow"))
        lay.addWidget(QLabel("Qual é a sua intenção agora?", objectName="dialogTitle"))
        self.intention = QLineEdit(placeholderText="Terminar o relatório")
        self.intention.textChanged.connect(lambda _: self.error.setText(""))
        lay.addWidget(self.intention)
        self.error = QLabel(objectName="error")
        lay.addWidget(self.error)

        lay.addWidget(QLabel("Duração", objectName="muted"))
        row = QHBoxLayout()
        self.group = QButtonGroup(self)
        for minutes in (25, 50, 90):
            b = QPushButton(f"{minutes} min", checkable=True)
            b.setProperty("minutes", minutes)
            self.group.addButton(b)
            row.addWidget(b)
            if minutes == 50:
                b.setChecked(True)
        lay.addLayout(row)

        lay.addSpacing(10)
        buttons = QHBoxLayout()
        cancel = QPushButton("Cancelar")
        cancel.clicked.connect(self.reject)
        start = QPushButton("Entrar", objectName="primary")
        start.setDefault(True)
        start.clicked.connect(self._accept)
        buttons.addStretch()
        buttons.addWidget(cancel)
        buttons.addWidget(start)
        lay.addLayout(buttons)

    def _accept(self) -> None:
        if not self.intention.text().strip():
            self.error.setText("Escreva sua intenção para começar.")
            self.intention.setFocus()
            return
        self.accept()

    def values(self) -> tuple[str, int]:
        return self.intention.text().strip(), int(self.group.checkedButton().property("minutes"))


class SummaryDialog(QDialog):
    """Espelho da sessão: sem culpa, só os números."""

    def __init__(self, parent: QWidget, s: dict):
        super().__init__(parent)
        self.setWindowTitle("MODO · Reflect")
        self.setMinimumWidth(440)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(28, 24, 28, 24)
        lay.setSpacing(8)

        title = "Sessão concluída" if s["completa"] else "Sessão encerrada"
        lay.addWidget(QLabel("REFLECT", objectName="eyebrow"))
        lay.addWidget(QLabel(title, objectName="dialogTitle"))
        lay.addWidget(QLabel(
            f"“{escape(s['intencao'])}” · {fmt_duration(s['duracao_s'])} de {s['planejado_min']} min",
            objectName="muted"))

        rows = "".join(
            f"<tr><td style='padding:3px 24px 3px 0'>{escape(h)}</td>"
            f"<td align='right'>{fmt_duration(sec)}</td></tr>"
            for h, sec in s["sites"]
        ) or "<tr><td>Nenhum site visitado</td></tr>"
        body = QLabel(f"<p><b>Onde o tempo foi</b></p><table>{rows}</table>")
        body.setTextFormat(Qt.TextFormat.RichText)
        lay.addWidget(body)

        n = s["distracoes_evitadas"]
        lay.addWidget(QLabel(
            f"{n} distração evitada" if n == 1 else f"{n} distrações evitadas"))

        notes = s["notificacoes"]
        if notes:
            text = "<p><b>Notificações guardadas durante a sessão</b></p>" + "".join(
                f"<p>{escape(t)} — <span style='color:#8a877f'>{escape(m)}</span></p>"
                for t, m in notes[-8:])
            n_label = QLabel(text)
            n_label.setTextFormat(Qt.TextFormat.RichText)
            n_label.setWordWrap(True)
            lay.addWidget(n_label)

        close = QPushButton("Fechar", objectName="primary")
        close.clicked.connect(self.accept)
        lay.addSpacing(8)
        lay.addWidget(close)
        lay.addWidget(QLabel(datetime.now().strftime("Encerrada às %H:%M"), objectName="muted"))
        principle = QLabel(PRINCIPIO, objectName="muted")
        principle.setWordWrap(True)
        lay.addWidget(principle)
