#!/usr/bin/env python3
"""Export and optimize product images from inventory.db for Instagram 4:5 posts & Reels."""

from __future__ import annotations

import json
import sqlite3
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any

from PIL import Image, ImageOps

ROOT_DIR = Path(__file__).resolve().parent.parent
DB_PATH = ROOT_DIR / "_app" / "inventory.db"
OUT_DIR = Path(__file__).resolve().parent
MEDIA_DIR = OUT_DIR / "media"
CATALOG_PATH = OUT_DIR / "catalog.json"
STATE_PATH = OUT_DIR / "state.json"

TARGET_W = 1080
TARGET_H = 1350
JPEG_QUALITY = 84

# Priority order for Instagram slides (best visual hook first)
LABEL_PRIORITY = {
    "On Idol": 1,
    "Styled": 1,
    "Dress Styled": 2,
    "Main": 3,
    "Features": 4,
    "Dress Only": 5,
    "Dress Features": 6,
    "Size Guide": 7,
}


def _sample_edge_color(img: Image.Image) -> tuple[int, int, int]:
    """Sample the dominant edge color so padded 1:1 images blend seamlessly into 4:5."""
    rgb = img.convert("RGB")
    w, h = rgb.size
    samples: list[tuple[int, int, int]] = []
    for x in range(0, w, max(1, w // 20)):
        samples.append(rgb.getpixel((x, 0)))
        samples.append(rgb.getpixel((x, h - 1)))
    for y in range(0, h, max(1, h // 20)):
        samples.append(rgb.getpixel((0, y)))
        samples.append(rgb.getpixel((w - 1, y)))
    # Quantize slightly to find dominant background color
    quantized = [((r // 4) * 4, (g // 4) * 4, (b // 4) * 4) for r, g, b in samples]
    dominant = Counter(quantized).most_common(1)[0][0]
    return dominant


def convert_to_ig_4x5(src_path: Path, dst_path: Path) -> None:
    """Convert any PNG/WEBP/JPG to an Instagram-ready 1080x1350 JPEG."""
    dst_path.parent.mkdir(parents=True, exist_ok=True)
    with Image.open(src_path) as raw:
        img = ImageOps.exif_transpose(raw)
        if img.mode in ("RGBA", "LA", "P"):
            bg = Image.new("RGBA", img.size, (255, 255, 255, 255))
            img_rgba = img.convert("RGBA")
            img = Image.alpha_composite(bg, img_rgba).convert("RGB")
        else:
            img = img.convert("RGB")

        w, h = img.size
        ratio = w / h if h else 1.0

        # Already 4:5 (0.8) within 3% tolerance -> direct resize
        if abs(ratio - (TARGET_W / TARGET_H)) <= 0.03:
            out = img.resize((TARGET_W, TARGET_H), Image.Resampling.LANCZOS)
        else:
            # Fit inside 1080x1350 and blend onto matching edge color
            scale = min(TARGET_W / w, TARGET_H / h)
            new_w = max(1, int(round(w * scale)))
            new_h = max(1, int(round(h * scale)))
            resized = img.resize((new_w, new_h), Image.Resampling.LANCZOS)
            edge_color = _sample_edge_color(resized)
            out = Image.new("RGB", (TARGET_W, TARGET_H), edge_color)
            offset_x = (TARGET_W - new_w) // 2
            offset_y = (TARGET_H - new_h) // 2
            out.paste(resized, (offset_x, offset_y))

        out.save(dst_path, format="JPEG", quality=JPEG_QUALITY, optimize=True, progressive=True)


def _select_images(images: list[dict[str, str]], max_slides: int = 5) -> list[dict[str, str]]:
    """Select the cleanest, non-duplicate set of slides for a product."""
    ordered = sorted(images, key=lambda x: LABEL_PRIORITY.get(x.get("label", ""), 50))
    selected: list[dict[str, str]] = []
    seen_size_guide = False
    for item in ordered:
        label = item.get("label", "")
        if label == "Size Guide":
            if seen_size_guide:
                continue
            seen_size_guide = True
        selected.append(item)
        if len(selected) >= max_slides:
            break
    return selected


def build_catalog_and_jobs() -> tuple[list[dict[str, Any]], list[tuple[Path, Path]]]:
    """Read inventory.db and prepare catalog entries + image conversion tasks."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row

    products = conn.execute(
        """
        SELECT id, sort_order, category, product_no, folder_rel_path,
               amazon_sku, title, color, design_group, mrp, images_json
        FROM products
        ORDER BY category ASC, sort_order ASC
        """
    ).fetchall()

    size_rows = conn.execute(
        "SELECT product_id, size_num, price, stock FROM sizes ORDER BY product_id, size_num"
    ).fetchall()
    conn.close()

    sizes_by_product: dict[str, list[dict[str, int]]] = {}
    for sr in size_rows:
        sizes_by_product.setdefault(sr["product_id"], []).append(
            {"size": sr["size_num"], "price": sr["price"], "stock": sr["stock"]}
        )

    catalog: list[dict[str, Any]] = []
    jobs: list[tuple[Path, Path]] = []

    for row in products:
        pid = row["id"]
        sku = (row["amazon_sku"] or row["product_no"] or pid).strip()
        safe_key = f"{row['category']}_{sku}".replace(" ", "_").replace("/", "_")
        src_folder = ROOT_DIR / row["folder_rel_path"]
        raw_images = json.loads(row["images_json"] or "[]")
        chosen = _select_images(raw_images, max_slides=5)

        exported_rel_paths: list[dict[str, str]] = []
        for idx, img_meta in enumerate(chosen, start=1):
            src_file = src_folder / img_meta["filename"]
            if not src_file.exists():
                continue
            dst_rel = Path("media") / safe_key / f"{idx:02d}.jpg"
            dst_file = OUT_DIR / dst_rel
            if not dst_file.exists():
                jobs.append((src_file, dst_file))
            exported_rel_paths.append(
                {
                    "path": dst_rel.as_posix(),
                    "label": img_meta.get("label", "Product"),
                }
            )

        if not exported_rel_paths:
            continue

        psizes = sizes_by_product.get(pid, [])
        in_stock_sizes = [s for s in psizes if s["stock"] > 0]
        price_pool = [s["price"] for s in (in_stock_sizes or psizes) if s["price"] > 0]
        min_price = min(price_pool) if price_pool else 490
        max_price = max(price_pool) if price_pool else min_price
        avail_size_nums = [s["size"] for s in in_stock_sizes] or [s["size"] for s in psizes]

        catalog.append(
            {
                "id": pid,
                "key": safe_key,
                "category": row["category"],
                "sku": sku,
                "title": row["title"] or sku,
                "color": row["color"] or "",
                "design_group": row["design_group"] or "",
                "mrp": row["mrp"] or 3200,
                "min_price": min_price,
                "max_price": max_price,
                "sizes": avail_size_nums,
                "images": exported_rel_paths,
            }
        )

    return catalog, jobs


def main() -> int:
    if not DB_PATH.exists():
        print(f"ERROR: Database not found at {DB_PATH}", file=sys.stderr)
        return 1

    MEDIA_DIR.mkdir(parents=True, exist_ok=True)
    catalog, jobs = build_catalog_and_jobs()
    print(f"Catalog products: {len(catalog)} | Images to convert: {len(jobs)}")

    done = 0
    errors = 0
    if jobs:
        with ThreadPoolExecutor(max_workers=8) as pool:
            futures = {pool.submit(convert_to_ig_4x5, s, d): (s, d) for s, d in jobs}
            for fut in as_completed(futures):
                done += 1
                try:
                    fut.result()
                except Exception as exc:
                    errors += 1
                    src, _ = futures[fut]
                    print(f"WARN failed {src}: {exc}")
                if done % 200 == 0 or done == len(jobs):
                    print(f"Processed {done}/{len(jobs)} images...")

    CATALOG_PATH.write_text(json.dumps(catalog, indent=2, ensure_ascii=False), encoding="utf-8")
    if not STATE_PATH.exists():
        STATE_PATH.write_text(
            json.dumps(
                {
                    "posted_posts": [],
                    "posted_reels": [],
                    "history": [],
                },
                indent=2,
            ),
            encoding="utf-8",
        )

    total_bytes = sum(p.stat().st_size for p in MEDIA_DIR.rglob("*.jpg"))
    print(f"Done! Exported {len(catalog)} products, media size: {total_bytes / (1024 * 1024):.1f} MB, errors: {errors}")
    return 0 if errors == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
