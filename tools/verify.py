"""Screenshot each reproduced page with headless Chrome and diff it against the
original PDF rendering, so "looks exactly like the handout" is measured, not hoped for.

Run:  python tools/verify.py [page ...]
Outputs: tools/screenshots/page-N.png, tools/screenshots/diff-N.png
"""

from __future__ import annotations

import json
import pathlib
import subprocess
import sys

from PIL import Image, ImageChops, ImageFilter

import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[1]
SHOTS = ROOT / "tools" / "screenshots"
REF = ROOT / "tools" / "reference"
CHROME = pathlib.Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe")
SCALE = 2  # CSS px per PDF point -> matches the 144 dpi reference render


def shoot(page_number: int) -> pathlib.Path:
    SHOTS.mkdir(parents=True, exist_ok=True)
    out = SHOTS / f"page-{page_number}.png"
    url = (ROOT / "index.html").as_uri() + f"?page={page_number}&u={SCALE}"
    subprocess.run(
        [
            str(CHROME),
            "--headless=new",
            "--disable-gpu",
            "--hide-scrollbars",
            "--force-device-scale-factor=1",
            "--disable-lcd-text",
            "--font-render-hinting=none",
            "--window-size=1080,1560",
            "--virtual-time-budget=4000",
            f"--screenshot={out}",
            url,
        ],
        check=True,
        capture_output=True,
        timeout=120,
    )
    return out


def diff(page_number: int) -> dict:
    shot = Image.open(SHOTS / f"page-{page_number}.png").convert("RGB")
    ref = Image.open(REF / f"page{page_number}.png").convert("RGB")
    if shot.size != ref.size:
        shot = shot.crop((0, 0, ref.width, ref.height))
        if shot.size != ref.size:
            shot = shot.resize(ref.size)

    delta = ImageChops.difference(shot, ref)
    gray = delta.convert("L")
    arr = np.asarray(gray, dtype=np.float32)
    mean = float(arr.mean())
    bad = int((arr > 40).sum())
    # structural metric: ignore antialiasing/stroke-weight differences
    blur = np.asarray(gray.filter(ImageFilter.GaussianBlur(1.6)), dtype=np.float32)
    structural = float((blur > 60).sum()) / blur.size * 100
    amplified = gray.point(lambda v: min(255, v * 4))
    amplified.save(SHOTS / f"diff-{page_number}.png")
    return {
        "page": page_number,
        "mean_abs_diff": round(mean, 3),
        "pct_pixels_over_40": round(100 * bad / arr.size, 3),
        "pct_structural_over_60": round(structural, 3),
    }


def main() -> int:
    wanted = [int(a) for a in sys.argv[1:]]
    if not wanted:
        data = json.loads((ROOT / "assets" / "data" / "handout.json").read_text(encoding="utf-8"))
        wanted = [p["number"] for p in data["pages"]]

    results = []
    for number in wanted:
        shoot(number)
        results.append(diff(number))
    print(json.dumps(results, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

