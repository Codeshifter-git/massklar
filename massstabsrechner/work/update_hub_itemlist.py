#!/usr/bin/env python3
"""Sync the hub's 'Alle Maßstäbe' ItemList (JSON-LD) with the generator's SCALES.

The scale-page generator (build_scale_pages.py) does not touch the hub.
Whenever a scale page is added, run this to insert the new ListItem entries
into the hub's ItemList in SCALES order and renumber positions 1..N.
It only touches the ItemList whose items are scale URLs (1-zu-...),
never the tools ItemList. Idempotent: exits unchanged when already in sync.

Usage: python3 update_hub_itemlist.py
"""
import re
import sys
from pathlib import Path

WORK = Path(__file__).resolve().parent
BASE = WORK.parent  # massstabsrechner/
sys.path.insert(0, str(WORK))

from build_scale_pages import SCALES, slug_of  # noqa: E402

HUB = BASE / "index.html"
SITE = "https://massklar-rechner.de/massstabsrechner/"


def label_of(key):
    num, den = key
    return f"{num}:{den}"


def desired_items():
    return [
        (i + 1, f"Maßstab {label_of(key)}", SITE + slug_of(key) + "/")
        for i, key in enumerate(SCALES)
    ]


def main():
    html = HUB.read_text(encoding="utf-8")
    # Find the ItemList block whose items are scale pages (1-zu- URLs).
    m = re.search(
        r'("@type": "ItemList",\n\s*"name": "Alle Maßstäbe im Überblick",\n\s*"itemListElement": \[)(.*?)(\n  \])',
        html,
        flags=re.S,
    )
    if not m:
        print("ERROR: scale ItemList block not found in hub")
        sys.exit(1)
    head, body, tail = m.group(1), m.group(2), m.group(3)
    existing = re.findall(
        r'"position": (\d+),\n\s*"name": "([^"]+)",\n\s*"url": "([^"]+)"', body
    )
    items = desired_items()
    existing_urls = [u for _, _, u in existing]
    desired_urls = [u for _, _, u in items]
    if existing_urls == desired_urls:
        print(f"ItemList already in sync: {len(items)} items, nothing to do.")
        return
    new_body = ""
    for pos, name, url in items:
        comma = "," if pos < len(items) else ""
        new_body += (
            f'\n    {{\n      "@type": "ListItem",\n      "position": {pos},\n'
            f'      "name": "{name}",\n      "url": "{url}"\n    }}{comma}'
        )
    html = html[: m.start()] + head + new_body + tail + html[m.end():]
    HUB.write_text(html, encoding="utf-8")
    added = [u for u in desired_urls if u not in existing_urls]
    print(f"ItemList updated: {len(existing)} -> {len(items)} items.")
    for u in added:
        print(f"  added {u}")


if __name__ == "__main__":
    main()
