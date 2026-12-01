"""Make zoomed side-by-side crops (reference above, our render below) for inspection."""

from __future__ import annotations

import sys

from PIL import Image

ROOT_S = "tools/screenshots"
ROOT_R = "tools/reference"
SCALE = 2


def stack(page: int, box, factor: int = 3, out: str | None = None) -> str:
    x0, y0, x1, y1 = [int(round(v * SCALE)) for v in box]
    ref = Image.open(f"{ROOT_R}/page{page}.png").convert("RGB").crop((x0, y0, x1, y1))
    shot = Image.open(f"{ROOT_S}/page-{page}.png").convert("RGB").crop((x0, y0, x1, y1))
    w, h = ref.size
    canvas = Image.new("RGB", (w, h * 2 + 6), (255, 0, 0))
    canvas.paste(ref, (0, 0))
    canvas.paste(shot, (0, h + 6))
    canvas = canvas.resize((w * factor, (h * 2 + 6) * factor), Image.NEAREST)
    path = out or f"{ROOT_S}/zoom-p{page}.png"
    canvas.save(path)
    return path


if __name__ == "__main__":
    page = int(sys.argv[1])
    box = [float(v) for v in sys.argv[2:6]]
    print(stack(page, box, int(sys.argv[6]) if len(sys.argv) > 6 else 3))
