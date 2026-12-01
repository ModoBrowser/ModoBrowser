"""Visual do MODO: minimalista, silencioso e contemporâneo."""

STYLE = """
* { font-size: 13px; color: #2b2a27; }
QMainWindow, #container { background: #f5f3ee; }

#focusBar { background: #f5f3ee; border-bottom: 1px solid #e4e0d6; }
#focusLabel { color: #5e5b54; font-size: 13px; letter-spacing: 0.5px; }
#focusEnd { border: none; color: #8a877f; padding: 2px 8px; background: transparent; }
#focusEnd:hover { color: #2b2a27; }

QProgressBar#loading { background: transparent; border: none; max-height: 2px; }
QProgressBar#loading::chunk { background: #8fae90; }

#sidebar { background: #fffdf9; border-right: 1px solid #e4e0d6; }
#sideTitle { color: #8a877f; font-size: 12px; padding: 0 6px; }
#sideHint { color: #a8a49b; font-size: 12px; padding: 4px 6px; }
QListWidget { border: none; background: transparent; outline: 0; }
QListWidget::item { border-radius: 8px; padding: 0; margin: 1px 0; }
QListWidget::item:hover { background: #f1eee7; }
QListWidget::item:selected { background: #ebe7dd; }
#tabClose { border: none; background: transparent; color: #a8a49b; font-size: 15px; }
#tabClose:hover { color: #2b2a27; }

QPushButton { background: transparent; border: 1px solid #e4e0d6; border-radius: 8px;
              padding: 7px 12px; text-align: left; }
QPushButton:hover { background: #f1eee7; }
QPushButton#primary { background: #2b2a27; color: #f5f3ee; border-color: #2b2a27; text-align: center; }
QPushButton#primary:hover { background: #45433e; }
QPushButton:checked { background: #ebe7dd; border-color: #c9c4b8; }

#palette { background: #fffdf9; border: 1px solid #d9d4c8; border-radius: 14px; }
#palette QLineEdit { border: none; border-bottom: 1px solid #e4e0d6; border-radius: 0;
                     padding: 12px 14px; font-size: 16px; background: transparent; }
#palette QListWidget::item { padding: 8px 12px; }

#toast { background: #2b2a27; color: #f5f3ee; border-radius: 10px; padding: 10px 16px; }

QDialog { background: #fffdf9; }
QDialog QLineEdit { border: 1px solid #d9d4c8; border-radius: 8px; padding: 9px 10px; font-size: 15px;
                    background: #ffffff; }
#eyebrow { color: #5f7a61; font-size: 11px; letter-spacing: 3px; }
#dialogTitle { font-size: 20px; font-family: Georgia, "Times New Roman", serif; }
#muted { color: #8a877f; }
#error { color: #a33b2d; }
"""
