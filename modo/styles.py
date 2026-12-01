"""Visual do MODO: minimalista, silencioso e contemporâneo.

Três paletas: "claro" de dia, "noite" (mais quente, depois das 19h) e "escuro"
quando o sistema está em modo escuro. Em config.json, "tema" pode ser
"auto" (padrão), "claro", "noite" ou "escuro".
"""

from string import Template

PALETTES = {
    "claro": dict(
        bg="#f5f3ee", surface="#fffdf9", fg="#2b2a27", soft="#5e5b54", muted="#8a877f",
        faint="#a8a49b", line="#e4e0d6", line2="#d9d4c8", hover="#f1eee7", sel="#ebe7dd",
        accent="#5f7a61", accent2="#8fae90", input="#ffffff", danger="#a33b2d", primary_hover="#45433e",
    ),
    "noite": dict(
        bg="#efe6d8", surface="#f7efe2", fg="#3a2f25", soft="#5f5040", muted="#927f69",
        faint="#ad9c86", line="#e0d3bf", line2="#d3c3ab", hover="#ebe0cf", sel="#e4d6c1",
        accent="#8a6a3d", accent2="#c49a5c", input="#fbf5ec", danger="#9c3b25", primary_hover="#54473a",
    ),
    "escuro": dict(
        bg="#1c1b19", surface="#242320", fg="#e8e5de", soft="#bdb8ad", muted="#8f8b82",
        faint="#6f6b63", line="#33312d", line2="#403d38", hover="#2c2a27", sel="#353330",
        accent="#8fae90", accent2="#8fae90", input="#1f1e1c", danger="#e08a7a", primary_hover="#cfcbc2",
    ),
}


def pick_palette(preference: str, system_dark: bool, hour: int) -> str:
    """Escolhe a paleta: respeita a preferência; no automático segue o sistema e o relógio."""
    if preference in PALETTES:
        return preference
    if system_dark:
        return "escuro"
    if hour >= 19 or hour < 6:
        return "noite"
    return "claro"


_TEMPLATE = Template("""
* { font-size: 13px; color: $fg; }
QMainWindow, #container { background: $bg; }

#focusBar { background: $bg; border-bottom: 1px solid $line; }
#focusLabel { color: $soft; font-size: 13px; letter-spacing: 0.5px; }
#focusEnd { border: none; color: $muted; padding: 2px 8px; background: transparent; }
#focusEnd:hover { color: $fg; }
QProgressBar#sessionProgress, QProgressBar#loading { background: transparent; border: none; }
QProgressBar#sessionProgress::chunk { background: $accent2; }
QProgressBar#loading::chunk { background: $accent2; }

#sidebar { background: $surface; border-right: 1px solid $line; }
#sideTitle { color: $muted; font-size: 12px; padding: 0 6px; }
#sideHint { color: $faint; font-size: 12px; padding: 4px 6px; }
QListWidget { border: none; background: transparent; outline: 0; }
QListWidget::item { border-radius: 8px; padding: 0; margin: 1px 0; }
QListWidget::item:hover { background: $hover; }
QListWidget::item:selected { background: $sel; color: $fg; }
#tabClose { border: none; background: transparent; color: $faint; font-size: 15px; }
#tabClose:hover { color: $fg; }

QPushButton { background: transparent; border: 1px solid $line; border-radius: 8px;
              padding: 7px 12px; text-align: left; }
QPushButton:hover { background: $hover; }
QPushButton#primary { background: $fg; color: $bg; border-color: $fg; text-align: center; }
QPushButton#primary:hover { background: $primary_hover; }
QPushButton#quiet { border: none; color: $muted; text-align: center; }
QPushButton#quiet:hover { color: $fg; background: transparent; }
QPushButton#choice { text-align: center; padding: 9px 18px; }
QPushButton:checked { background: $sel; border-color: $line2; }

#palette { background: $surface; border: 1px solid $line2; border-radius: 14px; }
#palette QLineEdit { border: none; border-bottom: 1px solid $line; border-radius: 0;
                     padding: 12px 14px; font-size: 16px; background: transparent; }
#palette QListWidget::item { padding: 8px 12px; }

#toast { background: $fg; color: $bg; border-radius: 10px; padding: 10px 16px; }

#screen { background: $bg; }
#screen QLineEdit { border: none; border-bottom: 1px solid $line2; border-radius: 0; padding: 10px 2px;
                    font-size: 22px; background: transparent; selection-background-color: $sel; }
#screen QLineEdit:focus { border-bottom: 1px solid $fg; }
#brand { color: $muted; font-size: 12px; letter-spacing: 5px; }
#eyebrow { color: $accent; font-size: 11px; letter-spacing: 4px; }
#screenTitle { font-size: 30px; font-family: Georgia, "Times New Roman", serif; }
#muted { color: $muted; }
#error { color: $danger; }
#siteName { color: $soft; }
#siteTime { color: $muted; }
QProgressBar#siteBar { background: $line; border: none; border-radius: 3px; }
QProgressBar#siteBar::chunk { background: $accent2; border-radius: 3px; }
#principle { color: $faint; font-size: 12px; }
""")


def build_style(name: str) -> str:
    return _TEMPLATE.substitute(PALETTES[name])
