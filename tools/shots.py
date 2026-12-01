"""Screenshot the site itself (chrome + pages) at desktop and mobile widths."""

from __future__ import annotations

import pathlib
import subprocess

from PIL import Image

ROOT = pathlib.Path(__file__).resolve().parents[1]
CHROME = pathlib.Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe")
OUT = ROOT / "tools" / "screenshots"

SHOTS = [
    ("site-desktop", 1280, 900, 1, ""),
    ("site-desktop-scrolled", 1280, 900, 1, "#page-4"),
    ("site-mobile", 390, 844, 2, ""),
    ("site-full", 1280, 9000, 1, ""),
]

for name, width, height, scale, fragment in SHOTS:
    url = (ROOT / "index.html").as_uri() + fragment
    path = OUT / (name + ".png")
    subprocess.run(
        [str(CHROME), "--headless=new", "--disable-gpu", "--hide-scrollbars",
         f"--force-device-scale-factor={scale}", f"--window-size={width},{height}",
         "--virtual-time-budget=5000", f"--screenshot={path}", url],
        check=True, capture_output=True, timeout=180,
    )
    if name == "site-full":
        thumb = Image.open(path)
        thumb.resize((thumb.width // 4, thumb.height // 4)).save(OUT / "site-full-small.png")
    print(path)
