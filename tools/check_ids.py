"""Sanity-check the generated HTML: unique ids, anchors for every page and card."""

from __future__ import annotations

import collections
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parents[1]
html = (ROOT / "index.html").read_text(encoding="utf-8")

ids = re.findall(r'id="([^"]+)"', html)
counts = collections.Counter(ids)
dupes = [k for k, v in counts.items() if v > 1]
pages = [i for i in ids if i.startswith("page-")]
cards = [i for i in ids if not i.startswith("page-")]

print(f"ids={len(ids)} unique={len(counts)} dupes={dupes}")
print(f"page anchors={len(pages)} -> {pages}")
print(f"card anchors={len(cards)}")
for card in cards:
    print("  ", card)

links = re.findall(r'href="#([^"]+)"', html)
broken = [link for link in links if link not in counts]
print(f"internal links={len(links)} broken={broken}")
