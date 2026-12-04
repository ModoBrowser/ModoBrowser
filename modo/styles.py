"""Visual do MODO: minimalista, silencioso e contemporâneo.

Três paletas: "claro" de dia, "noite" (mais quente, depois das 19h) e "escuro"
quando o sistema está em modo escuro. Em config.json, "tema" pode ser
"auto" (padrão), "claro", "noite" ou "escuro".
"""

from string import Template

PALETTES = {
    # Cores da marca: Tinta #1A1A18, Papel #F1EDE4, Noite #141413, Selo #B8432F
    "claro": dict(
        bg="#FAF8F3", surface="#FFFDF8", fg="#1A1A18", soft="#5E5B55", muted="#6F6C65",
        faint="#A09C93", line="#E8E3D8", line2="#D9D3C6", hover="#F1EDE4", sel="#E9E3D6",
        accent="#B8432F", accent2="#B8432F", input="#FFFFFF", danger="#A3321F", primary_hover="#3A3936",
    ),
    "noite": dict(
        bg="#EDE6D9", surface="#F5EFE4", fg="#2A231C", soft="#5A4F44", muted="#6E6256",
        faint="#9A8E80", line="#DED4C4", line2="#CFC3B0", hover="#E7DFD0", sel="#E0D6C4",
        accent="#A63C29", accent2="#B8432F", input="#FAF5EC", danger="#9C3B25", primary_hover="#4A4038",
    ),
    "escuro": dict(
        bg="#141413", surface="#1C1C1A", fg="#F1EDE4", soft="#C9C4B9", muted="#9A968D",
        faint="#6F6C65", line="#2A2A27", line2="#3A3935", hover="#22221F", sel="#2E2D2A",
        accent="#D9705B", accent2="#B8432F", input="#1A1A18", danger="#E08A7A", primary_hover="#D9D4C9",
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
#tabDot { background: $line2; border-radius: 4px; margin: 4px; }
#tabTitleSleeping { color: $muted; }
#tabPreview { background: $surface; border: 1px solid $line2; border-radius: 10px; padding: 6px; }
QSplitter::handle { background: $line; }
QSplitter::handle:hover { background: $line2; }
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

#findBar { background: $surface; border: 1px solid $line2; border-radius: 12px; }
#findBar QLineEdit { border: none; background: transparent; padding: 6px 4px; font-size: 14px; }
#updateBar { background: $surface; border: 1px solid $line2; border-radius: 12px; }
#updateBar QPushButton { padding: 6px 14px; }
#toast { background: $fg; color: $bg; border-radius: 10px; padding: 10px 16px; }

#screen { background: $bg; }
#screen QLineEdit { border: none; border-bottom: 1px solid $line2; border-radius: 0; padding: 10px 2px;
                    font-size: 22px; background: transparent; selection-background-color: $sel; }
#screen QLineEdit:focus { border-bottom: 1px solid $fg; }
#brand { color: $fg; font-size: 15px; letter-spacing: 7px; }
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
