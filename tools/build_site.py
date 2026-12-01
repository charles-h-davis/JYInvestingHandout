"""Build the static website from the extracted scene graph.

Every element is placed with the exact geometry of the original PDF, expressed in
scalable CSS units so the page stays pixel-faithful at any zoom while remaining real,
selectable HTML text (not images).

Run:  python tools/build_site.py
"""

from __future__ import annotations

import html
import json
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parents[1]
DATA = ROOT / "assets" / "data" / "handout.json"
OUT = ROOT / "index.html"

TITLE = "JYInvesting Securities Report"
SUBTITLE = "University of Warwick | Warwick Business School Society"

HEADING_MIN = 15.0   # card titles
SECTION_MIN = 11.5   # "Investment Projections", "Risks & Mitigations", ...


def esc(text: str) -> str:
    return html.escape(text, quote=False)


def slug(text: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return re.sub(r"-{2,}", "-", s)


def num(value) -> str:
    s = f"{float(value):.3f}".rstrip("0").rstrip(".")
    return s or "0"


def svg_of(arts: list[dict]) -> str:
    parts = ['<svg class="art" viewBox="0 0 540 780" aria-hidden="true" focusable="false">']
    for a in arts:
        attrs = [f'd="{a["d"]}"']
        if a.get("fill"):
            attrs.append(f'fill="{a["fill"]}"')
        else:
            attrs.append('fill="none"')
        if a.get("evenOdd"):
            attrs.append('fill-rule="evenodd"')
        if a.get("fillOpacity") is not None:
            attrs.append(f'fill-opacity="{a["fillOpacity"]}"')
        if a.get("stroke"):
            attrs.append(f'stroke="{a["stroke"]}"')
            attrs.append(f'stroke-width="{num(a.get("width") or 1)}"')
            if a.get("strokeOpacity") is not None:
                attrs.append(f'stroke-opacity="{a["strokeOpacity"]}"')
            if a.get("cap"):
                attrs.append(f'stroke-linecap="{a["cap"]}"')
            if a.get("join"):
                attrs.append(f'stroke-linejoin="{a["join"]}"')
            if a.get("dash"):
                dash = re.sub(r"[\[\]]", "", str(a["dash"])).split()
                if dash:
                    attrs.append(f'stroke-dasharray="{" ".join(dash)}"')
        parts.append(f'<path {" ".join(attrs)}/>')
    parts.append("</svg>")
    return "".join(parts)


def text_style(el: dict) -> str:
    bits = [
        f'--x:{num(el["x"])}',
        f'--y:{num(el["y"])}',
        f'--size:{num(el["size"])}',
        f'color:{el["color"]}',
    ]
    if el.get("ls"):
        bits.append(f'--ls:{num(el["ls"])}')
    if el.get("rot"):
        bits.append(f"--rot:{num(el['rot'])}deg")
    if el.get("opacity") is not None:
        bits.append(f'opacity:{el["opacity"]}')
    return ";".join(bits)


def text_tag(el: dict, page_number: int) -> tuple[str, str]:
    """Return (tag, extra class) for a text run."""
    size = float(el["size"])
    bold = bool(el.get("bold"))
    if page_number == 1 and size > 20:
        return "h1", "title"
    if size >= HEADING_MIN and bold:
        return "h2", "card-title"
    if size >= SECTION_MIN and bold:
        return "h3", "sec-title"
    if size >= 13 and not bold:
        return "p", "lead"
    return "p", ""


def anchor_for(el: dict) -> str:
    return f'<a class="anchor" id="{slug(el["text"])}" style="--y:{num(el["y"])}" aria-hidden="true"></a>'


def render_page(page: dict) -> str:
    n = page["number"]
    out: list[str] = []
    art_buf: list[dict] = []

    def flush() -> None:
        if art_buf:
            out.append(svg_of(art_buf))
            art_buf.clear()

    for el in page["elements"]:
        kind = el["kind"]
        if kind == "art":
            art_buf.append(el)
            continue
        flush()
        if kind == "image":
            out.append(
                '<img class="img" src="%s" alt="" width="%d" height="%d" '
                'style="--x:%s;--y:%s;--w:%s;--h:%s">'
                % (el["src"], el["px"][0], el["px"][1],
                   num(el["x"]), num(el["y"]), num(el["w"]), num(el["h"]))
            )
            continue
        tag, cls = text_tag(el, n)
        style = text_style(el)
        role = el.get("role", "body")
        classes = "t r-" + ("disp" if role.startswith("display") else "body")
        if el.get("rot"):
            classes += " rot"
        if el.get("bold"):
            classes += " b"
        if cls:
            classes += " " + cls
        extra = anchor_for(el) if 15.0 <= float(el["size"]) and el.get("bold") else ""
        out.append(f'{extra}<{tag} class="{classes}" style="{style}">{esc(el["text"])}</{tag}>')
    flush()

    return (
        f'<section class="page" id="page-{n}" data-page="{n}" '
        f'aria-label="Handout page {n} of {len(PAGE_LABELS)}">'
        f'<div class="sheet">{"".join(out)}</div></section>'
    )


PAGE_LABELS: list[str] = []


def nav_html(pages: list[dict]) -> str:
    chips = []
    for page in pages:
        n = page["number"]
        label = PAGE_LABELS[n - 1]
        chips.append(
            f'<a class="chip" href="#page-{n}" title="Page {n}: {esc(label)}">'
            f'<span class="chip-n">{n}</span><span class="chip-t">{esc(label)}</span></a>'
        )
    return "".join(chips)


def card_labels(pages: list[dict]) -> list[str]:
    labels = ["Cover"]
    for page in pages[1:]:
        titles = [e["text"] for e in page["elements"]
                  if e["kind"] == "text" and float(e["size"]) >= HEADING_MIN and e.get("bold")]
        name = titles[0] if titles else f"Page {page['number']}"
        labels.append(re.split(r"\s*\(", name)[0])
    return labels


TEMPLATE = """<!DOCTYPE html>
<html lang="en-GB">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>@@TITLE@@ &mdash; @@SUBTITLE@@</title>
<meta name="description" content="@@TITLE@@ by @@SUBTITLE@@: equity research on 15 securities, reproduced page for page from the printed handout.">
<meta name="color-scheme" content="light">
<link rel="preload" href="assets/fonts/aptos-display.woff2" as="font" type="font/woff2" crossorigin>
<link rel="preload" href="assets/fonts/aptos-display-bold.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="assets/css/site.css">
</head>
<body id="top">
<a class="skip-link" href="#page-1">Skip to the report</a>

<header class="bar">
  <div class="bar-in">
    <a class="brand" href="#top">
      <span class="brand-mark" aria-hidden="true"></span>
      <span class="brand-text"><strong>@@TITLE@@</strong><small>@@SUBTITLE@@</small></span>
    </a>
    <nav class="chips" aria-label="Handout pages">@@NAV@@</nav>
    <div class="bar-actions">
      <button class="btn" id="zoom-toggle" type="button" aria-pressed="false" title="Toggle between fitting the page width and 1:1 size">1:1 size</button>
      <a class="btn btn-solid" href="JYInvestingHandout.pdf" download><span class="btn-full">Download PDF</span><span class="btn-short">PDF</span></a>
    </div>
  </div>
</header>

<main class="deck" id="main">
@@PAGES@@
</main>

<footer class="foot">
  <p>@@TITLE@@ &middot; @@SUBTITLE@@ &middot; Charles Davis, Artur Sagitov, William Phillips</p>
  <p class="foot-note">Reproduced page for page from the original PDF handout. Figures are as printed and are not investment advice.</p>
</footer>

<script src="assets/js/site.js" defer></script>
</body>
</html>
"""


def main() -> int:
    data = json.loads(DATA.read_text(encoding="utf-8"))
    pages = data["pages"]
    global PAGE_LABELS
    PAGE_LABELS = card_labels(pages)

    doc = (TEMPLATE
           .replace("@@TITLE@@", TITLE)
           .replace("@@SUBTITLE@@", SUBTITLE)
           .replace("@@NAV@@", nav_html(pages))
           .replace("@@PAGES@@", "\n".join(render_page(p) for p in pages)))

    OUT.write_text(doc, encoding="utf-8")
    print(f"wrote {OUT.name} ({OUT.stat().st_size / 1024:.0f} KB), {len(pages)} pages")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

