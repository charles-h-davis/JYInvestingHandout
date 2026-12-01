"""Extract the handout PDF into a JSON scene graph (vector art + exact text runs).

The PDF is a PowerPoint export: every visual is either a filled/stroked vector path
or a real text run, so it can be reproduced exactly as SVG + positioned HTML.

Run:  python tools/extract.py [--render]
Outputs:
  assets/data/handout.json            scene graph consumed by tools/build_site.py
  assets/img/page{N}-image{xref}.jpg  embedded raster images (if any)
  tools/reference/page{N}.png         reference renders of the original (with --render)
"""

from __future__ import annotations

import json
import pathlib
import sys

import pymupdf

ROOT = pathlib.Path(__file__).resolve().parents[1]
PDF = ROOT / "JYInvestingHandout.pdf"
DATA_OUT = ROOT / "assets" / "data" / "handout.json"
IMG_DIR = ROOT / "assets" / "img"
REF_DIR = ROOT / "tools" / "reference"

FONT_ROLE = {
    # PDF font name -> CSS role; the builder maps roles to font stacks.
    "Aptos Display": "display",
    "Aptos Display,Bold": "display-bold",
    "Aptos": "body",
    "Aptos,Bold": "body-bold",
}


def px(value: float) -> float:
    """Round to 3 decimals: sub-0.001pt exact, compact JSON."""
    return round(float(value), 3)


def color_hex(rgb) -> str | None:
    if rgb is None:
        return None
    return "#%02x%02x%02x" % tuple(max(0, min(255, round(c * 255))) for c in rgb)


def path_data(items) -> str:
    """Convert PyMuPDF drawing items into an SVG path `d` string (top-down coords).

    Consecutive items are joined into one continuous subpath: emitting a fresh
    `M` for every segment would turn a donut chart into a set of overlapping
    loops, and even-odd filling would then punch holes out of it.
    """
    parts: list[str] = []
    cur: tuple[float, float] | None = None

    def same(a, b) -> bool:
        return b is not None and abs(a.x - b[0]) < 0.005 and abs(a.y - b[1]) < 0.005

    for item in items:
        kind = item[0]
        if kind == "re":
            rect = item[1]
            x0, y0, x1, y1 = rect.x0, rect.y0, rect.x1, rect.y1
            parts.append(f"M{px(x0)} {px(y0)}H{px(x1)}V{px(y1)}H{px(x0)}Z")
            cur = (x0, y0)
        elif kind == "l":
            a, b = item[1], item[2]
            if not same(a, cur):
                parts.append(f"M{px(a.x)} {px(a.y)}")
            parts.append(f"L{px(b.x)} {px(b.y)}")
            cur = (b.x, b.y)
        elif kind == "c":
            p1, p2, p3, p4 = item[1], item[2], item[3], item[4]
            if not same(p1, cur):
                parts.append(f"M{px(p1.x)} {px(p1.y)}")
            parts.append(
                f"C{px(p2.x)} {px(p2.y)} {px(p3.x)} {px(p3.y)} {px(p4.x)} {px(p4.y)}"
            )
            cur = (p4.x, p4.y)
        elif kind == "qu":
            quad = item[1]
            pts = [quad.ul, quad.ur, quad.lr, quad.ll]
            parts.append("M" + "L".join(f"{px(p.x)} {px(p.y)}" for p in pts) + "Z")
            cur = (pts[0].x, pts[0].y)
        else:  # pragma: no cover - unexpected primitive
            raise SystemExit(f"unhandled drawing primitive: {kind!r}")
    return "".join(parts)


CAP = {0: "butt", 1: "round", 2: "square"}
JOIN = {0: "miter", 1: "round", 2: "bevel"}


def norm_drawing(d) -> dict | None:
    kind = d.get("type")
    if kind not in ("f", "s", "fs"):
        return None
    out = {
        "d": path_data(d["items"]),
        "fill": color_hex(d.get("fill")) if kind in ("f", "fs") else None,
        "stroke": color_hex(d.get("color")) if kind in ("s", "fs") else None,
        "seqno": d.get("seqno", 0),
    }
    if d.get("width"):
        out["width"] = px(d["width"])
    if d.get("fill_opacity") is not None and round(d["fill_opacity"], 3) != 1:
        out["fillOpacity"] = round(d["fill_opacity"], 3)
    if d.get("stroke_opacity") is not None and round(d["stroke_opacity"], 3) != 1:
        out["strokeOpacity"] = round(d["stroke_opacity"], 3)
    if d.get("even_odd"):
        out["evenOdd"] = True
    caps = d.get("lineCap")
    if isinstance(caps, (tuple, list)) and len(caps) == 3:
        names = [CAP.get(c) for c in caps]
        if names[0] and len(set(names)) == 1:
            out["cap"] = names[0]
        else:
            out["caps"] = names
    join = d.get("lineJoin")
    if isinstance(join, (int, float)) and int(join) in JOIN:
        out["join"] = JOIN[int(join)]
    dashes = d.get("dashes")
    if dashes and dashes not in ("[] 0", "[]0"):
        out["dash"] = dashes
    return out


def run_text(trace) -> tuple[str, float, float]:
    """Return (text, start_x, baseline_y) for one text run."""
    text = "".join(chr(c[0]) for c in trace["chars"])
    first = trace["chars"][0]
    return text, px(first[2][0]), px(first[2][1])


def run_end(trace) -> float:
    return px(trace["chars"][-1][3][2])


def css_angle(trace) -> float:
    """Text direction as a CSS rotation in degrees (0 for ordinary horizontal runs).

    PyMuPDF reports the text direction in screen space (y pointing down), which is
    the same convention as CSS rotate(), so the values map across directly.
    """
    dx, dy = trace["dir"]
    if abs(dy) < 0.002:
        return 0.0
    import math

    return round(math.degrees(math.atan2(dy, dx)), 2)


class FontMetrics:
    """Advance widths from the fonts embedded in the PDF.

    The PDF positions every glyph itself (PowerPoint bakes kerning into the text
    operators), so a run's printed width can differ from the browser's natural
    advance sum. Comparing the two gives an exact per-run letter-spacing fix.
    """

    def __init__(self, doc):
        from fontTools.ttLib import TTFont
        import io

        self.metrics: dict[str, tuple[dict, object, int]] = {}
        for page in doc:
            for font in page.get_fonts(full=True):
                xref, basefont = font[0], font[3]
                plain = basefont.split("+", 1)[-1].replace("#20", " ")
                if plain in self.metrics:
                    continue
                buf = doc.extract_font(xref)[3]
                if not buf:
                    continue
                try:
                    tt = TTFont(io.BytesIO(buf), fontNumber=0)
                except Exception:
                    continue
                self.metrics[plain] = (tt.getBestCmap() or {}, tt["hmtx"], tt["head"].unitsPerEm)

    def advance(self, font_name: str, char: str, size: float) -> float:
        entry = self.metrics.get(font_name)
        if not entry:
            return 0.0
        cmap, hmtx, upem = entry
        gname = cmap.get(ord(char))
        if not gname:
            return 0.0
        return hmtx[gname][0] * size / upem


def extract_page(page, number: int, assets: list[dict], fm: "FontMetrics") -> dict:
    elements: list[dict] = []

    for d in page.get_drawings():
        art = norm_drawing(d)
        if art is None or not art["d"]:
            continue
        elements.append({"kind": "art", "seqno": art.pop("seqno"), **art})

    # Text runs, merged across PowerPoint's artificial run splits on one baseline.
    prev = None
    for trace in page.get_texttrace():
        text, x, y = run_text(trace)
        if not text:
            continue
        font = trace["font"]
        size = float(trace["size"])
        chars = trace["chars"]
        natural = sum(fm.advance(font, chr(c[0]), size) for c in chars)
        # printed width: distance between first and last glyph *along the text
        # direction* (vertical labels have identical x for every glyph) plus the
        # final glyph's advance
        dir_x, dir_y = trace["dir"]
        dx_chars = chars[-1][2][0] - chars[0][2][0]
        dy_chars = chars[-1][2][1] - chars[0][2][1]
        printed = dx_chars * dir_x + dy_chars * dir_y
        printed += fm.advance(font, chr(chars[-1][0]), size)
        angle = css_angle(trace)
        style = (
            font,
            round(size, 2),
            tuple(round(c, 3) for c in trace["color"]),
            round(y, 2),
            round(trace.get("opacity") or 1, 3),
        )
        if prev is not None and prev["_style"] == style and abs(prev["_end"] - x) < 0.6 \
                and not prev.get("rot") and not angle:
            prev["text"] += text
            prev["_natural"] += natural
            prev["_printed"] += printed
            prev["_end"] = run_end(trace)
            continue
        span = {
            "kind": "text",
            "seqno": trace["seqno"],
            "x": x,
            "y": y,
            "size": px(size),
            "font": font,
            "role": FONT_ROLE.get(font, "body"),
            "bold": "Bold" in font,
            "color": color_hex(trace["color"]),
            "text": text,
            "_style": style,
            "_end": run_end(trace),
            "_natural": natural,
            "_printed": printed,
        }
        if trace.get("opacity") is not None and round(trace["opacity"], 3) != 1:
            span["opacity"] = round(trace["opacity"], 3)
        if angle:
            span["rot"] = angle
        elements.append(span)
        prev = span

    for el in elements:
        if el["kind"] != "text":
            continue
        drift = el.pop("_printed") - el.pop("_natural")
        el.pop("_style", None)
        el.pop("_end", None)
        gaps = max(1, len(el["text"]) - 1)
        letter_spacing = drift / gaps
        if abs(letter_spacing) >= 0.0022:
            el["ls"] = round(letter_spacing, 4)

    # Embedded raster images (the handout has exactly one, on page 4).
    for img in page.get_images(full=True):
        xref = img[0]
        info = page.parent.extract_image(xref)
        name = f"page{number}-image{xref}.{info['ext']}"
        IMG_DIR.mkdir(parents=True, exist_ok=True)
        (IMG_DIR / name).write_bytes(info["image"])
        for rect in page.get_image_rects(xref):
            seq = max((e["seqno"] for e in elements), default=0) + 1
            elements.append({
                "kind": "image",
                "seqno": seq,
                "src": f"assets/img/{name}",
                "x": px(rect.x0),
                "y": px(rect.y0),
                "w": px(rect.width),
                "h": px(rect.height),
                "px": [info["width"], info["height"]],
            })
        assets.append({"page": number, "file": name,
                       "width": info["width"], "height": info["height"]})

    elements.sort(key=lambda e: (e["seqno"], 0 if e["kind"] == "art" else 1))
    return {
        "number": number,
        "width": px(page.rect.width),
        "height": px(page.rect.height),
        "elements": elements,
    }


def main() -> int:
    render = "--render" in sys.argv
    doc = pymupdf.open(PDF)
    fm = FontMetrics(doc)
    assets: list[dict] = []
    pages = [extract_page(page, i + 1, assets, fm) for i, page in enumerate(doc)]

    DATA_OUT.parent.mkdir(parents=True, exist_ok=True)
    DATA_OUT.write_text(
        json.dumps(
            {"source": PDF.name, "title": doc.metadata.get("title") or "",
             "pages": pages, "assets": assets},
            ensure_ascii=False,
            indent=1,
        ),
        encoding="utf-8",
    )

    if render:
        REF_DIR.mkdir(parents=True, exist_ok=True)
        for i, page in enumerate(doc):
            page.get_pixmap(dpi=144).save(REF_DIR / f"page{i + 1}.png")

    n_art = sum(1 for p in pages for e in p["elements"] if e["kind"] == "art")
    n_text = sum(1 for p in pages for e in p["elements"] if e["kind"] == "text")
    print(f"pages={len(pages)} art={n_art} text-runs={n_text} images={len(assets)}")
    print(f"wrote {DATA_OUT.relative_to(ROOT)} ({DATA_OUT.stat().st_size / 1024:.0f} KB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
