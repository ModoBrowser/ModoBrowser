# Receita do PyInstaller para gerar o Foco no Windows, no macOS e no Linux.
# Uso: pyinstaller --noconfirm --clean foco.spec
import sys

sys.path.insert(0, SPECPATH)  # SPECPATH: pasta deste arquivo, definida pelo PyInstaller
from foco import __version__

if sys.platform == "win32":
    ICON = "foco/assets/icon.ico"
elif sys.platform == "darwin":
    ICON = "foco/assets/icon.icns"
else:
    ICON = "foco/assets/icon.png"

a = Analysis(
    ["main.py"],
    datas=[("foco/assets", "foco/assets")],
    excludes=["tkinter"],
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,  # modo pasta: abre mais rápido e funciona melhor com o QtWebEngine
    name="Foco",
    console=False,
    icon=ICON,
    upx=False,
)

coll = COLLECT(exe, a.binaries, a.datas, name="Foco", upx=False)

if sys.platform == "darwin":
    app = BUNDLE(
        coll,
        name="Foco.app",
        icon=ICON,
        bundle_identifier="app.foco.navegador",
        info_plist={
            "CFBundleName": "Foco",
            "CFBundleDisplayName": "Foco",
            "CFBundleShortVersionString": __version__,
            "CFBundleVersion": __version__,
            "NSHighResolutionCapable": True,
            "LSApplicationCategoryType": "public.app-category.productivity",
            "NSCameraUsageDescription": "Sites que você permitir podem usar a câmera.",
            "NSMicrophoneUsageDescription": "Sites que você permitir podem usar o microfone.",
            "NSLocationUsageDescription": "Sites que você permitir podem usar sua localização.",
        },
    )
