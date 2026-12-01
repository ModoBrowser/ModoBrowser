"""Gera os ícones do app (png, ico, icns e svg) a partir de modo/logo.py.

Uso: python scripts/gerar_icones.py
Precisa do rsvg-convert (librsvg) e do Pillow. Os ícones já vêm prontos no
repositório; rode só se mudar o logo.
"""

import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from modo.logo import TINTA, app_icon_svg, mark_svg  # noqa: E402

ASSETS = ROOT / "modo" / "assets"
SIZES = [16, 24, 32, 48, 64, 128, 256, 512, 1024]


def render(svg: str, px: int) -> Image.Image:
    with tempfile.TemporaryDirectory() as tmp:
        src, out = Path(tmp) / "i.svg", Path(tmp) / "i.png"
        src.write_text(svg, encoding="utf-8")
        subprocess.run(["rsvg-convert", "-w", str(px), "-h", str(px), "-o", str(out), str(src)], check=True)
        return Image.open(out).convert("RGBA").copy()


def main() -> None:
    ASSETS.mkdir(parents=True, exist_ok=True)
    images = {px: render(app_icon_svg(px), px) for px in SIZES}

    images[1024].save(ASSETS / "icon.png")
    ico_sizes = [16, 24, 32, 48, 64, 128, 256]
    images[256].save(ASSETS / "icon.ico", sizes=[(s, s) for s in ico_sizes],
                     append_images=[images[s] for s in ico_sizes if s != 256])
    # No Mac o ícone ocupa 824 de 1024 px, com respiro em volta, como os demais apps do Dock.
    def mac(px: int) -> Image.Image:
        inner = round(px * 824 / 1024)
        canvas = Image.new("RGBA", (px, px), (0, 0, 0, 0))
        canvas.paste(render(app_icon_svg(inner), inner), ((px - inner) // 2,) * 2)
        return canvas
    icns_sizes = [16, 32, 64, 128, 256, 512, 1024]
    mac_images = {s: mac(s) for s in icns_sizes}
    mac_images[1024].save(ASSETS / "icon.icns", append_images=[mac_images[s] for s in icns_sizes if s != 1024])

    (ASSETS / "icon.svg").write_text(app_icon_svg(1024), encoding="utf-8")
    (ASSETS / "logo.svg").write_text(mark_svg(TINTA), encoding="utf-8")
    print("Ícones gerados em", ASSETS)


if __name__ == "__main__":
    main()
