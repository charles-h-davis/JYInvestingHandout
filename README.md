# JYInvesting Securities Report — web edition

The printed handout (`JYInvestingHandout.pdf`, 8 pages, 540 × 780 pt) rebuilt as a
website that looks the same and reads the same, word for word.

**Open `index.html`** in a browser, or serve the folder:

```powershell
python -m http.server 8000   # then visit http://localhost:8000
```

## What it is

Every page of the PDF is reproduced at its exact geometry as real HTML, not as an
image:

* **Text** is copied glyph-for-glyph out of the PDF (PyMuPDF text trace), so the
  wording, punctuation (`–`, `’`, `£`), figures and line breaks match the handout.
  It stays selectable, searchable and copyable.
* **Typography** uses the actual Aptos Display / Aptos subsets embedded in the PDF,
  converted to `woff2` (`assets/fonts/`), so the letterforms are identical.
* **Charts** (football fields, bar charts, radar, donut, state map) are real SVG
  rebuilt from the PDF vector operators, plus the one embedded JPEG on page 4.
* One CSS unit `--u` (= px per PDF point) scales a whole page, so pages stay
  geometrically exact on any screen and text is re-rasterised at the right size.

## Layout

```
index.html                     generated site (8 handout pages + nav)
JYInvestingHandout.pdf         the original handout, offered as a download
assets/css/site.css            page geometry, scaling, chrome, print styles
assets/js/site.js              fit / 1:1 toggle, page highlighting, keyboard nav, deep links
assets/fonts/*.woff2           Aptos subsets extracted from the PDF
assets/img/page4-image27.jpeg  the single raster image in the document
assets/data/handout.json       generated scene graph (not committed)
tools/                         build + verification pipeline
```

## Rebuilding

```powershell
pip install pymupdf pillow fonttools brotli

python tools/extract.py --render   # PDF -> scene graph + reference page renders
python tools/fonts.py --write      # embedded fonts -> woff2
python tools/build_site.py         # scene graph -> index.html
```

## Verifying fidelity

```powershell
python tools/verify.py        # screenshot every page in headless Chrome, diff vs the PDF
python tools/check_ids.py     # unique ids, no broken deep links
python tools/check_print.py   # print the site to PDF, compare page size + content
python tools/shots.py         # desktop / mobile screenshots of the site itself
python tools/zoom.py 2 25 28 200 48 5   # zoomed reference-vs-render crop for eyeballing
```

`verify.py` renders each page at 2× (144 dpi) from both the PDF and Chrome and reports
the difference. Because the artwork and the font are literally the same, what remains
is antialiasing and rasteriser stroke weight: structural difference is ~0.6–1.6 % of
pixels, and text/chart geometry lands within about 0.5 pt of the original. Amplified
diff images land in `tools/screenshots/diff-N.png`.

`tools/calibrate.py` measures the text baseline offset (it confirmed the `--k-*`
constants in `site.css` are right to <0.05 px).

## Site features

* Sticky bar with page-jump chips (numbers on small screens, names when there is room).
* `1:1 size` toggle renders the handout at its true physical size for reading detail;
  the default fits the page width.
* Deep links per security, e.g. `#national-grid-lse-ng`, `#asml-euronext-amsterdam-asml`,
  plus `#page-4` per handout page.
* Keyboard: `←`/`→`, `PgUp`/`PgDn`, `Home`/`End` move between pages.
* Printing emits one handout page per sheet at 540 × 780 pt, with no site chrome.
* Progressive enhancement: the deck is plain HTML/CSS and works without JavaScript.

## Publishing

The site is static, so GitHub Pages can serve it straight from this repository:

1. Push the repository to GitHub (`main` branch).
2. Repository → **Settings → Pages → Build and deployment → Source: Deploy from a branch**,
   branch `main`, folder `/ (root)`, save.
3. `index.html` is served at `https://<user>.github.io/JYInvestingHandout/`.

There is no build step at deploy time — `index.html`, `assets/` and the PDF are the
whole site. Any static host (Netlify, Cloudflare Pages, Vercel, S3) works the same way.

## Notes

* The fonts are the subsetted Aptos faces embedded in the PDF itself, covering every
  character the handout uses. If the report is edited later, regenerate the subsets
  from the new PDF (`python tools/fonts.py --write`) rather than typing new characters.
* Figures, prices and valuations are as printed in the handout and are not investment
  advice.
