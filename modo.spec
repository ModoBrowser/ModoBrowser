# Receita do PyInstaller para gerar o MODO no Windows, no macOS e no Linux.
# Uso: pyinstaller --noconfirm --clean modo.spec
import sys

sys.path.insert(0, SPECPATH)  # SPECPATH: pasta deste arquivo, definida pelo PyInstaller
from modo import __version__

if sys.platform == "win32":
    ICON = "modo/assets/icon.ico"
elif sys.platform == "darwin":
    ICON = "modo/assets/icon.icns"
else:
    ICON = "modo/assets/icon.png"

a = Analysis(
    ["main.py"],
    datas=[("modo/assets", "modo/assets"), ("modo/plugins_exemplo", "modo/plugins_exemplo")],
    excludes=["tkinter"],
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,  # modo pasta: abre mais rápido e funciona melhor com o QtWebEngine
    name="MODO",
    console=False,
    icon=ICON,
    upx=False,
)

coll = COLLECT(exe, a.binaries, a.datas, name="MODO", upx=False)

if sys.platform == "darwin":
    app = BUNDLE(
        coll,
        name="MODO.app",
        icon=ICON,
        bundle_identifier="app.modo.navegador",
        info_plist={
            "CFBundleName": "MODO",
            "CFBundleDisplayName": "MODO",
            "CFBundleShortVersionString": __version__,
            "CFBundleVersion": __version__,
            "NSHighResolutionCapable": True,
            "LSApplicationCategoryType": "public.app-category.productivity",
            "NSCameraUsageDescription": "Sites que você permitir podem usar a câmera.",
            "NSMicrophoneUsageDescription": "Sites que você permitir podem usar o microfone.",
            "NSLocationUsageDescription": "Sites que você permitir podem usar sua localização.",
        },
    )
