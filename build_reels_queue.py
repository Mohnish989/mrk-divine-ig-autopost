#!/usr/bin/env python3
"""Prepare real making Reels from '01 Latest Making Reels' (skipping SHRI-LGD-001)."""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parent.parent
SRC_REELS_DIR = ROOT_DIR / "01 Latest Making Reels"
BASE_DIR = Path(__file__).resolve().parent
DST_REELS_DIR = BASE_DIR / "reels"
CATALOG_PATH = BASE_DIR / "catalog.json"
REELS_QUEUE_PATH = BASE_DIR / "reels_queue.json"
STATE_PATH = BASE_DIR / "state.json"

# Already posted as latest Reel on Instagram (do not re-upload)
SKIP_SKUS = {"SHRI-LGD-001"}


def main() -> int:
    catalog = {p["sku"]: p for p in json.loads(CATALOG_PATH.read_text(encoding="utf-8"))}
    DST_REELS_DIR.mkdir(parents=True, exist_ok=True)

    queue: list[dict[str, Any]] = []
    for mp4 in sorted(SRC_REELS_DIR.glob("*.mp4")):
        m = re.search(r"(SHRI-LGD-\d+)", mp4.name, re.IGNORECASE)
        sku = m.group(1).upper() if m else mp4.stem
        if sku in SKIP_SKUS:
            print(f"Skipping already-posted Reel: {mp4.name} ({sku})")
            continue

        dst = DST_REELS_DIR / mp4.name
        if not dst.exists() or dst.stat().st_size != mp4.stat().st_size:
            shutil.copy2(mp4, dst)

        prod = catalog.get(sku, {})
        queue.append(
            {
                "id": sku,
                "sku": sku,
                "title": prod.get("title", sku),
                "color": prod.get("color", ""),
                "min_price": prod.get("min_price", 490),
                "sizes": prod.get("sizes") or [1, 2, 3, 4, 5, 6, 7, 8],
                "video_path": f"reels/{mp4.name}",
            }
        )

    REELS_QUEUE_PATH.write_text(json.dumps(queue, indent=2, ensure_ascii=False), encoding="utf-8")

    state = (
        json.loads(STATE_PATH.read_text(encoding="utf-8"))
        if STATE_PATH.exists()
        else {"posted_carousels": [], "posted_reels": [], "history": []}
    )
    state["posted_reels"] = []
    STATE_PATH.write_text(json.dumps(state, indent=2, ensure_ascii=False), encoding="utf-8")

    total_mb = sum((BASE_DIR / item["video_path"]).stat().st_size for item in queue) / (1024 * 1024)
    print(f"Prepared {len(queue)} making Reels ({total_mb:.1f} MB) -> {REELS_QUEUE_PATH}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
