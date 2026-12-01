"""Print the site to PDF with headless Chrome and compare it to the original handout."""

from __future__ import annotations

import pathlib
import subprocess

import numpy as np
import pymupdf
from PIL import Image, ImageChops, ImageFilter

ROOT = pathlib.Path(__file__).resolve().parents[1]
CHROME = pathlib.Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe")
OUT = ROOT / "tools" / "screenshots" / "site-print.pdf"

subprocess.run(
    [str(CHROME), "--headless=new", "--disable-gpu", "--no-pdf-header-footer",
     "--virtual-time-budget=8000", f"--print-to-pdf={OUT}", (ROOT / "index.html").as_uri()],
    check=True, capture_output=True, timeout=180,
)

printed = pymupdf.open(OUT)
original = pymupdf.open(ROOT / "JYInvestingHandout.pdf")
print(f"printed pages={len(printed)}  original pages={len(original)}")
print("printed page size:", printed[0].rect, " original page size:", original[0].rect)

for i in range(min(len(printed), len(original))):
    a = Image.frombytes("RGB", (printed[i].get_pixmap(dpi=72).width, printed[i].get_pixmap(dpi=72).height),
                        printed[i].get_pixmap(dpi=72).samples)
    b = Image.frombytes("RGB", (original[i].get_pixmap(dpi=72).width, original[i].get_pixmap(dpi=72).height),
                        original[i].get_pixmap(dpi=72).samples)
    if a.size != b.size:
        a = a.resize(b.size)
    gray = ImageChops.difference(a, b).convert("L").filter(ImageFilter.GaussianBlur(1.0))
    arr = np.asarray(gray, dtype=np.float32)
    print(f"  page {i + 1}: structural diff {100 * float((arr > 60).sum()) / arr.size:.2f}%")
