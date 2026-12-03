#!/usr/bin/env python3
"""Build carousels.json grouping same-design colour variants using only Styled (bg) images."""

from __future__ import annotations

import json
import re
from collections import defaultdict
from pathlib import Path
from typing import Any

BASE_DIR = Path(__file__).resolve().parent
CATALOG_PATH = BASE_DIR / "catalog.json"
CAROUSELS_PATH = BASE_DIR / "carousels.json"
STATE_PATH = BASE_DIR / "state.json"


def _design_sort_key(name: str) -> tuple[int, str]:
    m = re.search(r"(\d+)", name)
    return (int(m.group(1)) if m else 9999, name.lower())


def _clean_design_title(titles: list[str]) -> str:
    """Derive a shared design theme name from colour-variant titles."""
    # Titles usually start with color name (e.g. 'Red Floral Beads', 'Lavender Floral Border')
    common_colors = {
        "red", "pink", "yellow", "green", "mint", "olive", "dark", "light",
        "blue", "sky", "slate", "turquoise", "orange", "peach", "purple",
        "lavender", "white", "cream", "maroon", "multicolour", "multi", "and",
    }
    stripped: list[str] = []
    for t in titles:
        words = t.split()
        while words and words[0].lower() in common_colors:
            words.pop(0)
        if words:
            stripped.append(" ".join(words))
    return stripped[0] if stripped else (titles[0] if titles else "Designer Poshak")


def main() -> int:
    catalog: list[dict[str, Any]] = json.loads(CATALOG_PATH.read_text(encoding="utf-8"))
    groups: dict[str, list[dict[str, Any]]] = defaultdict(list)

    for prod in catalog:
        dg = (prod.get("design_group") or "").strip()
        if not dg:
            continue
        styled = next((im for im in prod.get("images", []) if im.get("label") == "Styled"), None)
        if not styled:
            continue
        groups[dg].append(
            {
                "product_id": prod["id"],
                "sku": prod["sku"],
                "title": prod["title"],
                "color": prod.get("color") or "Designer",
                "min_price": prod.get("min_price", 490),
                "sizes": prod.get("sizes") or [1, 2, 3, 4, 5, 6, 7, 8],
                "image_path": styled["path"],
            }
        )

    carousels: list[dict[str, Any]] = []
    for dg in sorted(groups.keys(), key=_design_sort_key):
        items = groups[dg]
        if len(items) < 2:
            continue

        # Instagram allows max 10 slides per carousel; split larger groups cleanly
        chunks: list[list[dict[str, Any]]] = []
        if len(items) <= 10:
            chunks.append(items)
        else:
            mid = (len(items) + 1) // 2
            chunks.append(items[:mid])
            chunks.append(items[mid:])

        theme = _clean_design_title([x["title"] for x in items])
        for part_idx, chunk in enumerate(chunks, start=1):
            cid = dg if len(chunks) == 1 else f"{dg} (Part {part_idx})"
            colors = []
            for it in chunk:
                c = it["color"].strip()
                if c and c not in colors:
                    colors.append(c)
            all_sizes = sorted({s for it in chunk for s in it["sizes"]})
            min_price = min(it["min_price"] for it in chunk)
            carousels.append(
                {
                    "id": cid,
                    "design_group": dg,
                    "theme": theme,
                    "colors": colors,
                    "min_price": min_price,
                    "sizes": all_sizes,
                    "slides": chunk,
                }
            )

    CAROUSELS_PATH.write_text(json.dumps(carousels, indent=2, ensure_ascii=False), encoding="utf-8")

    # Initialize clean carousel state while preserving any reel/history records
    state = (
        json.loads(STATE_PATH.read_text(encoding="utf-8"))
        if STATE_PATH.exists()
        else {"posted_posts": [], "posted_reels": [], "history": []}
    )
    state["posted_carousels"] = []
    STATE_PATH.write_text(json.dumps(state, indent=2, ensure_ascii=False), encoding="utf-8")

    print(f"Built {len(carousels)} colour-variation carousels across {len(groups)} design groups.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
