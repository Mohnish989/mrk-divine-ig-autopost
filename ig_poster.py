#!/usr/bin/env python3
"""Automated Instagram daily poster (2 Posts + 1 Reel/day) via Official Graph API."""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import requests

from reel_maker import build_reel

BASE_DIR = Path(__file__).resolve().parent
CATALOG_PATH = BASE_DIR / "catalog.json"
STATE_PATH = BASE_DIR / "state.json"
OUT_DIR = BASE_DIR / "out"

GRAPH_VERSION = os.getenv("IG_GRAPH_VERSION", "v21.0")
GRAPH_BASE = f"https://graph.facebook.com/{GRAPH_VERSION}"
IST = timezone(timedelta(hours=5, minutes=30))

HASHTAGS = (
    "#LadduGopal #LadduGopalPoshak #KanhaJi #KanhaJiDress #ThakurJi #ThakurJiPoshak "
    "#MRKDivine #BalGopal #KrishnaDress #LadduGopalShringar #GopalJi #DevotionalWear"
)


def load_json(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


def save_json(path: Path, data: Any) -> None:
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


def build_caption(product: dict[str, Any], mode: str) -> str:
    title = product.get("title", "Designer Laddu Gopal Poshak")
    color = product.get("color", "")
    sku = product.get("sku", "")
    min_price = product.get("min_price", 490)
    sizes = product.get("sizes") or [1, 2, 3, 4, 5, 6]
    size_str = ", ".join(str(s) for s in sizes)
    cat_label = "Murti Styling & Poshak" if product.get("category") == "wear" else "Designer Laddu Gopal Poshak"

    hook = (
        f"✨ {title} — Shree Laddu Gopal Ji Poshak ✨"
        if mode == "post"
        else f"🎥 New Reel: {title} | {cat_label} ✨"
    )
    lines = [
        hook,
        "",
        f"🌸 Color: {color}" if color else "🌸 Handcrafted Devotional Collection",
        "💫 Thoughtfully crafted for daily Shringar & festive Darshan",
        f"📏 Available Sizes: {size_str}",
        f"💰 Starting at ₹{min_price} | SKU: {sku}",
        "",
        f'🛍️ To Order: DM us with SKU "{sku}" or visit the link in bio!',
        "",
        HASHTAGS,
    ]
    return "\n".join(lines)


def pick_next_product(catalog: list[dict[str, Any]], state: dict[str, Any], mode: str) -> dict[str, Any]:
    """Select next unposted product, alternating categories and avoiding same-day duplicates."""
    key_field = "posted_posts" if mode == "post" else "posted_reels"
    posted_ids = list(state.get(key_field, []))
    posted_set = set(posted_ids)

    pool = [p for p in catalog if p["id"] not in posted_set]
    if not pool:
        # Full cycle completed; start fresh
        state[key_field] = []
        pool = list(catalog)

    # For reels, start from the middle/reverse or avoid matching today's posts
    recent_today = {
        h.get("product_id")
        for h in state.get("history", [])[-4:]
    }
    non_recent = [p for p in pool if p["id"] not in recent_today]
    candidates = non_recent or pool

    # Alternate category (wear vs not_wear) relative to last run of this mode
    last_cat = state.get(f"last_{mode}_category")
    if last_cat:
        alt = [p for p in candidates if p.get("category") != last_cat]
        if alt:
            return alt[0]

    # For reels, reverse-order slightly if starting fresh so Reel & Post don't pick SKU #1 together
    if mode == "reel" and not posted_ids and len(candidates) > 10:
        return candidates[len(candidates) // 2]

    return candidates[0]


def raw_github_url(rel_path: str) -> str:
    repo = os.getenv("GITHUB_REPOSITORY", "Mohnish989/mrk-divine-ig-autopost")
    branch = os.getenv("GITHUB_REF_NAME", "main")
    clean_rel = rel_path.lstrip("/")
    return f"https://raw.githubusercontent.com/{repo}/{branch}/{clean_rel}"


def _graph_post(endpoint: str, data: dict[str, Any]) -> dict[str, Any]:
    resp = requests.post(f"{GRAPH_BASE}/{endpoint}", data=data, timeout=60)
    payload = resp.json()
    if resp.status_code >= 400 or "error" in payload:
        raise RuntimeError(f"Graph API POST {endpoint} failed ({resp.status_code}): {payload}")
    return payload


def _wait_container(container_id: str, token: str, timeout_sec: int = 180) -> None:
    deadline = time.time() + timeout_sec
    while time.time() < deadline:
        resp = requests.get(
            f"{GRAPH_BASE}/{container_id}",
            params={"fields": "status_code,status", "access_token": token},
            timeout=30,
        )
        data = resp.json()
        status = data.get("status_code")
        if status == "FINISHED":
            return
        if status in ("ERROR", "EXPIRED"):
            raise RuntimeError(f"Container {container_id} failed: {data}")
        time.sleep(5)
    raise TimeoutError(f"Timed out waiting for container {container_id}")


def publish_post(product: dict[str, Any], caption: str, ig_user_id: str, token: str) -> str:
    image_urls = [raw_github_url(im["path"]) for im in product.get("images", [])[:10]]
    if not image_urls:
        raise ValueError(f"No images for {product['id']}")

    if len(image_urls) == 1:
        c = _graph_post(
            f"{ig_user_id}/media",
            {"image_url": image_urls[0], "caption": caption, "access_token": token},
        )
        creation_id = c["id"]
    else:
        children: list[str] = []
        for url in image_urls:
            child = _graph_post(
                f"{ig_user_id}/media",
                {"image_url": url, "is_carousel_item": "true", "access_token": token},
            )
            children.append(child["id"])
        parent = _graph_post(
            f"{ig_user_id}/media",
            {
                "media_type": "CAROUSEL",
                "children": ",".join(children),
                "caption": caption,
                "access_token": token,
            },
        )
        creation_id = parent["id"]

    _wait_container(creation_id, token, timeout_sec=120)
    pub = _graph_post(
        f"{ig_user_id}/media_publish",
        {"creation_id": creation_id, "access_token": token},
    )
    return str(pub["id"])


def publish_reel(video_path: Path, caption: str, ig_user_id: str, token: str) -> str:
    file_size = video_path.stat().st_size
    init_res = _graph_post(
        f"{ig_user_id}/media",
        {
            "upload_type": "resumable",
            "media_type": "REELS",
            "caption": caption,
            "share_to_feed": "true",
            "access_token": token,
        },
    )
    container_id = init_res["id"]
    upload_uri = init_res.get("uri", f"https://rupload.facebook.com/ig-api-upload/{GRAPH_VERSION}/{container_id}")

    headers = {
        "Authorization": f"OAuth {token}",
        "offset": "0",
        "file_size": str(file_size),
        "Content-Type": "application/octet-stream",
    }
    with video_path.open("rb") as fh:
        up_resp = requests.post(upload_uri, headers=headers, data=fh.read(), timeout=180)
    up_json = up_resp.json()
    if up_resp.status_code >= 400 or not up_json.get("success", True):
        raise RuntimeError(f"Reel upload failed ({up_resp.status_code}): {up_json}")

    _wait_container(container_id, token, timeout_sec=240)
    pub = _graph_post(
        f"{ig_user_id}/media_publish",
        {"creation_id": container_id, "access_token": token},
    )
    return str(pub["id"])


def send_webhook(webhook_url: str, mode: str, product: dict[str, Any], caption: str) -> str:
    payload = {
        "mode": mode,
        "sku": product.get("sku"),
        "title": product.get("title"),
        "color": product.get("color"),
        "min_price": product.get("min_price"),
        "caption": caption,
        "image_urls": [raw_github_url(im["path"]) for im in product.get("images", [])],
    }
    resp = requests.post(webhook_url, json=payload, timeout=30)
    if resp.status_code >= 400:
        raise RuntimeError(f"Webhook failed ({resp.status_code}): {resp.text[:300]}")
    return f"webhook:{resp.status_code}"


def main() -> int:
    parser = argparse.ArgumentParser(description="MRK Divine Instagram Auto Poster")
    parser.add_argument("--mode", choices=["post", "reel"], required=True)
    parser.add_argument("--dry-run", action="store_true", help="Preview only; do not call Instagram API or mutate state")
    args = parser.parse_args()

    catalog = load_json(CATALOG_PATH, [])
    if not catalog:
        print("ERROR: catalog.json is empty or missing. Run prepare_media.py first.", file=sys.stderr)
        return 1

    state = load_json(STATE_PATH, {"posted_posts": [], "posted_reels": [], "history": []})
    product = pick_next_product(catalog, state, args.mode)
    caption = build_caption(product, args.mode)

    ig_user_id = os.getenv("IG_USER_ID", "").strip()
    ig_token = os.getenv("IG_ACCESS_TOKEN", "").strip()
    webhook_url = os.getenv("IG_WEBHOOK_URL", "").strip()

    is_dry = args.dry_run or (not webhook_url and (not ig_user_id or not ig_token))

    print(f"=== MRK DIVINE IG AUTOPOST ({args.mode.upper()}) ===")
    print(f"Selected: {product['id']} | {product['title']} | SKU: {product['sku']}")
    print("Image URLs:")
    for im in product.get("images", []):
        print(" -", raw_github_url(im["path"]))
    print("\nCaption:\n" + caption + "\n")

    reel_file: Path | None = None
    if args.mode == "reel":
        OUT_DIR.mkdir(parents=True, exist_ok=True)
        reel_file = OUT_DIR / f"reel_{product['key']}.mp4"
        print(f"Rendering 9:16 Reel -> {reel_file} ...")
        build_reel(product, BASE_DIR, reel_file)
        print(f"Reel ready ({reel_file.stat().st_size / (1024 * 1024):.2f} MB)")

    if is_dry:
        print(
            "\nDRY RUN: IG_USER_ID / IG_ACCESS_TOKEN (or IG_WEBHOOK_URL) not configured yet.\n"
            "Add them in GitHub Repo -> Settings -> Secrets and variables -> Actions to go live 24x7."
        )
        return 0

    if ig_user_id and ig_token:
        if args.mode == "post":
            media_id = publish_post(product, caption, ig_user_id, ig_token)
        else:
            assert reel_file is not None
            media_id = publish_reel(reel_file, caption, ig_user_id, ig_token)
    else:
        media_id = send_webhook(webhook_url, args.mode, product, caption)

    # Record success in state.json
    key_field = "posted_posts" if args.mode == "post" else "posted_reels"
    state.setdefault(key_field, []).append(product["id"])
    state[f"last_{args.mode}_category"] = product.get("category")
    state.setdefault("history", []).append(
        {
            "timestamp_ist": datetime.now(IST).isoformat(timespec="seconds"),
            "mode": args.mode,
            "product_id": product["id"],
            "sku": product["sku"],
            "media_id": media_id,
        }
    )
    state["history"] = state["history"][-200:]
    save_json(STATE_PATH, state)
    print(f"SUCCESS: Published {args.mode} -> media_id={media_id}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
