"""Extract the fonts embedded in the handout and report their Unicode coverage.

The PDF embeds subsetted copies of Aptos Display / Aptos (+Bold). Re-using those
subsets makes the website typographically identical to the printed handout, and
the subsets already contain exactly the glyphs the document needs.

Run:  python tools/fonts.py [--write]
"""

from __future__ import annotations

import io
import json
import pathlib
import sys

import pymupdf
from fontTools.ttLib import TTFont

ROOT = pathlib.Path(__file__).resolve().parents[1]
PDF = ROOT / "JYInvestingHandout.pdf"
DATA = ROOT / "assets" / "data" / "handout.json"
BUILD = ROOT / "assets" / "fonts"

RENAME = {
    "BCDEEE+Aptos Display": "JY-Aptos-Display",
    "BCDFEE+Aptos Display,Bold": "JY-Aptos-Display-Bold",
    "BCDGEE+Aptos": "JY-Aptos",
    "BCDIEE+Aptos,Bold": "JY-Aptos-Bold",
}
# The two Identity-H (Type0) copies carry the same font program as the WinAnsi
# ones above, so they are reported but not written out twice.
SKIP_WRITE = {"BCDHEE+Aptos Display", "BCDJEE+Aptos Display,Bold"}



def codepoints(font: TTFont) -> set[int]:
    best: set[int] = set()
    for table in font["cmap"].tables:
        if table.isUnicode():
            best |= set(table.cmap)
    return best


def main() -> int:
    write = "--write" in sys.argv
    doc = pymupdf.open(PDF)
    seen: dict[str, dict] = {}

    for page in doc:
        for font in page.get_fonts(full=True):
            xref, ext, ftype, basefont, name, enc = font[0], font[1], font[2], font[3], font[4], font[5]
            if basefont in seen:
                continue
            name_, ext_, _type, buf = doc.extract_font(xref)
            seen[basefont] = {
                "xref": xref, "ext": ext_, "type": ftype, "encoding": enc,
                "pdf_name": name, "bytes": len(buf) if buf else 0, "buf": buf,
            }

    data = json.loads(DATA.read_text(encoding="utf-8"))
    used = {p["number"]: set() for p in data["pages"]}
    for page in data["pages"]:
        for el in page["elements"]:
            if el["kind"] == "text":
                used[page["number"]] |= {ord(c) for c in el["text"]}

    BUILD.mkdir(parents=True, exist_ok=True)
    for basefont, info in seen.items():
        buf = info["buf"]
        print(f"\n{basefont}  ({info['type']}/{info['encoding']}, {info['bytes']} bytes, xref {info['xref']})")
        if not buf:
            print("  !! no font program embedded")
            continue
        try:
            font = TTFont(io.BytesIO(buf), fontNumber=0)
        except Exception as exc:  # pragma: no cover
            print(f"  !! cannot parse: {exc}")
            continue
        cps = codepoints(font)
        printable = {c for c in cps if 32 < c < 0x3000}
        print(f"  glyphs={font['maxp'].numGlyphs} unicode-cps={len(cps)}")
        probe = {"'": 0x2019, "-": 0x2013, "EUR": 0x20AC, "&": 0x26, "|": 0x7C,
                 "bullet": 0x2022, '"': 0x201C}
        print("  has:", {k: (v in cps) for k, v in probe.items()})
        if not cps:
            print("  no unicode cmap -> needs synthesis from the PDF ToUnicode CMap")

    all_used = set().union(*used.values())
    print("\ncharacters used in the document:", "".join(sorted(chr(c) for c in all_used)))
    print("total distinct:", len(all_used))

    # Does every text run have a glyph in the subset for its role?
    role_font = {
        "display": "BCDEEE+Aptos Display",
        "display-bold": "BCDFEE+Aptos Display,Bold",
        "body": "BCDGEE+Aptos",
        "body-bold": "BCDIEE+Aptos,Bold",
    }
    coverage: dict[str, set[int]] = {}
    for role, basefont in role_font.items():
        buf = seen[basefont]["buf"]
        coverage[role] = codepoints(TTFont(io.BytesIO(buf), fontNumber=0))
    missing = 0
    for page in data["pages"]:
        for el in page["elements"]:
            if el["kind"] != "text":
                continue
            gaps = [c for c in el["text"] if ord(c) not in coverage[el["role"]]]
            if gaps:
                missing += 1
                print(f"  p{page['number']} role={el['role']} missing={sorted(set(gaps))!r} text={el['text']!r}")
    print(f"\nruns with missing glyphs: {missing}")

    if write:
        for basefont, info in seen.items():
            buf = info["buf"]
            if not buf or basefont in SKIP_WRITE:
                continue
            font = TTFont(io.BytesIO(buf), fontNumber=0)
            family = RENAME.get(basefont, basefont)
            font["name"].setName(family, 1, 3, 1, 0x409)
            font["name"].setName("Regular", 2, 3, 1, 0x409)
            out = BUILD / f"{family.replace(' ', '-').lower()}.woff2"
            font.flavor = "woff2"
            font.save(out)
            print(f"wrote {out.relative_to(ROOT)} ({out.stat().st_size / 1024:.1f} KB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

