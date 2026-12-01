"""Calibrate the baseline constants (--k-*) by comparing the ink position of real
text lines in the Chrome screenshot against the same lines in the PDF rendering.

Run:  python tools/calibrate.py
"""

from __future__ import annotations

import json
import pathlib

import numpy as np
from PIL import Image

ROOT = pathlib.Path(__file__).resolve().parents[1]
SHOTS = ROOT / "tools" / "screenshots"
REF = ROOT / "tools" / "reference"
SCALE = 2
K = {"disp": 0.8, "disp-b": 0.8, "body": 0.8, "body-b": 0.8}


def ink_centroid(px: np.ndarray, axis: int) -> float:
    weight = (255.0 - px).sum(axis=axis)
    total = weight.sum()
    if total <= 0:
        return float("nan")
    idx = np.arange(len(weight))
    return float((weight * idx).sum() / total)


def shift_for(el: dict, ref_img, shot_img) -> tuple[float, float]:
    size = float(el["size"])
    x0 = el["x"]
    x1 = min(x0 + 260, 530)
    y0 = el["y"] - size * 1.25
    y1 = el["y"] + size * 0.45
    box = (int(x0 * SCALE), int(y0 * SCALE), int(x1 * SCALE), int(y1 * SCALE))
    ref = np.asarray(ref_img.convert("L"))[box[1]:box[3], box[0]:box[2]].astype(np.float32)
    shot = np.asarray(shot_img.convert("L"))[box[1]:box[3], box[0]:box[2]].astype(np.float32)
    if ref.shape != shot.shape or ref.size == 0:
        return float("nan"), float("nan")
    return ink_centroid(shot, 1) - ink_centroid(ref, 1), ink_centroid(shot, 0) - ink_centroid(ref, 0)


def main() -> int:
    data = json.loads((ROOT / "assets" / "data" / "handout.json").read_text(encoding="utf-8"))
    images: dict[int, tuple] = {}
    samples: dict[str, list[tuple[float, float, float]]] = {}

    for page in data["pages"]:
        n = page["number"]
        if n not in images:
            images[n] = (Image.open(REF / f"page{n}.png"), Image.open(SHOTS / f"page-{n}.png"))
        ref_img, shot_img = images[n]
        for el in page["elements"]:
            if el["kind"] != "text" or len(el["text"]) < 30 or float(el["size"]) < 8:
                continue
            key = ("disp" if el["role"].startswith("display") else "body") + ("-b" if el.get("bold") else "")
            if len(samples.get(key, [])) >= 12:
                continue
            dy, dx = shift_for(el, ref_img, shot_img)
            if dy == dy:
                samples.setdefault(key, []).append((dy, dx, float(el["size"])))

    print("baseline calibration (positive dy => our text sits too high):")
    for key, rows in samples.items():
        dys = [r[0] for r in rows]
        dxs = [r[1] for r in rows]
        sizes = [r[2] for r in rows]
        mean_dy = sum(dys) / len(dys)
        mean_dx = sum(dxs) / len(dxs)
        dk = sum(dy / (SCALE * size) for dy, size in zip(dys, sizes)) / len(sizes)
        print(
            f"  {key:<7} n={len(rows):2d}  dy={mean_dy:+6.2f}px  dx={mean_dx:+6.2f}px  "
            f"dk={dk:+.4f}em  ->  --k-{key}: {K.get(key, 0.8) + dk:.4f}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
