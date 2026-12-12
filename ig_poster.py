#!/usr/bin/env python3
"""Automated Instagram + Facebook Page daily poster (8 AM Reel + 7 PM Carousel)."""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import requests

from youtube_poster import crosspost_youtube_short

BASE_DIR = Path(__file__).resolve().parent
CATALOG_PATH = BASE_DIR / "catalog.json"
CAROUSELS_PATH = BASE_DIR / "carousels.json"
REELS_QUEUE_PATH = BASE_DIR / "reels_queue.json"
YOUTUBE_BACKLOG_PATH = BASE_DIR / "youtube_backlog.json"
STATE_PATH = BASE_DIR / "state.json"

GRAPH_VERSION = os.getenv("IG_GRAPH_VERSION", "v22.0")
GRAPH_BASE = f"https://graph.facebook.com/{GRAPH_VERSION}"
IST = timezone(timedelta(hours=5, minutes=30))

# Exact 5 high-intent niche hashtags (Instagram algorithm optimal)
HASHTAGS_5 = [
    "#LadduGopalPoshak",
    "#KanhaJiDress",
    "#ThakurJiShringar",
    "#ShriGoriArts",
    "#HandmadePoshak",
]

# Curated devotional & trending Krishna / Vrindavan / Bhakti tracks verified in Meta GET /ig_audio
NICHE_AUDIO_TRACKS = [
    {"audio_id": "1015015747550408", "title": "कान्हा तुझे कहाँ मैं ढूँढूँ", "artist": "Anju Kataria"},
    {"audio_id": "214989466449705", "title": "Mere Nain", "artist": "Prateek Gandhi"},
    {"audio_id": "211471743282546", "title": "Raghupati Ragava Raja Ram (feat. Sandeep Das)", "artist": "Mike Block"},
    {"audio_id": "2417589738319876", "title": "Kannan Kuzhal", "artist": "Dhruv Goel"},
    {"audio_id": "1310837464075668", "title": "Raghupati Raghav", "artist": "stereogully"},
    {"audio_id": "191366358729796", "title": "Nanda Gopa", "artist": "Vijay Karthigeyan"},
    {"audio_id": "517243736060681", "title": "Yashoda", "artist": "Vijay Karthigeyan"},
    {"audio_id": "1803923983802801", "title": "Om", "artist": "stereogully"},
]

# Core devotional shopping SEO keywords pool (exact 25 selected per post)
BASE_KEYWORDS = [
    "Laddu Gopal poshak",
    "Kanha ji dress",
    "Thakur ji shringar",
    "Bal Gopal vastra",
    "handmade Laddu Gopal dress",
    "designer Kanha ji poshak",
    "Laddu Gopal ji clothes online",
    "Thakur ji poshak collection",
    "Gopal ji shringar dress",
    "Janmashtami special poshak",
    "Krishna ji poshak",
    "Laddu Gopal winter summer dress",
    "Shri Gori Arts poshak",
    "MRK Divine Laddu Gopal",
    "pure fabric Kanha ji dress",
    "floral Laddu Gopal poshak",
    "daily shringar Thakur ji dress",
    "festive Laddu Gopal vastra",
    "Laddu Gopal size 1 to 8 dress",
    "Kanhaiya ji heavy poshak",
    "Vrindavan style Laddu Gopal dress",
    "boutique Thakur ji poshak",
    "Laddu Gopal colourful dress",
    "Bhagwan ji poshak online",
    "Indian devotional idol dress",
]

SLIDE_EMOJIS = ["1️⃣", "2️⃣", "3️⃣", "4️⃣", "5️⃣", "6️⃣", "7️⃣", "8️⃣", "9️⃣", "🔟"]


def load_json(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


def save_json(path: Path, data: Any) -> None:
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


def build_25_keywords(theme: str, colors: list[str]) -> list[str]:
    """Return an exact list of 25 unique SEO keywords tailored to the design & colours."""
    dynamic: list[str] = []
    clean_theme = theme.strip().lower()
    if clean_theme:
        dynamic.append(f"{clean_theme} Laddu Gopal poshak")
    for c in colors[:4]:
        cc = c.strip()
        if cc:
            dynamic.append(f"{cc} Laddu Gopal dress")
            dynamic.append(f"{cc} Kanha ji poshak")

    seen: set[str] = set()
    final: list[str] = []
    for kw in dynamic + BASE_KEYWORDS:
        low = kw.lower()
        if low not in seen:
            seen.add(low)
            final.append(kw)
        if len(final) == 25:
            break
    return final


def build_carousel_caption(carousel: dict[str, Any]) -> str:
    """Build an engagement-focused Instagram/FB caption with 5 hashtags and 25 SEO keywords."""
    cid = carousel.get("id", "Designer Collection")
    theme = carousel.get("theme", "Designer Poshak")
    colors = carousel.get("colors", [])
    slides = carousel.get("slides", [])
    sizes = carousel.get("sizes") or [1, 2, 3, 4, 5, 6, 7, 8]
    min_price = carousel.get("min_price")  # Price intentionally omitted from public captions
    size_str = f"{min(sizes)} to {max(sizes)}" if len(sizes) > 1 else str(sizes[0])

    slide_lines = []
    for idx, sl in enumerate(slides):
        num = SLIDE_EMOJIS[idx] if idx < len(SLIDE_EMOJIS) else f"{idx + 1}."
        slide_lines.append(f"{num} {sl.get('color', 'Classic')} — SKU: {sl.get('sku', '')}")

    keywords_25 = build_25_keywords(theme, colors)
    assert len(HASHTAGS_5) == 5
    assert len(keywords_25) == 25

    lines = [
        f"राधे राधे! 🙏✨ एक ही पावन डिज़ाइन, {len(slides)} सुंदर रंगों में 👉 Swipe Karein!",
        "",
        f"🌸 {theme} Collection ({cid})",
        "💫 लड्डू गोपाल जी के दैनिक श्रृंगार और उत्सव दर्शन के लिए हाथ से बनी प्रीमियम पोशाक।",
        "",
        "🎨 Colours in this Carousel:",
        *slide_lines,
        "",
        f"📏 Available Sizes: {size_str}",
        "💬 Aapke Lalla par kaunsa colour sabse pyaara lagega? Comment mein Slide No. batayein! 👇",
        "🔖 Pasand aaye toh Save & Share zaroor karein!",
        "🛍️ Order karne ke liye apna pasandida SKU likh kar DM karein.",
        "",
        " ".join(HASHTAGS_5),
        "",
        "Keywords: " + ", ".join(keywords_25),
    ]
    return "\n".join(lines)


def build_reel_caption(reel_item: dict[str, Any]) -> str:
    title = str(reel_item.get("title", "Designer Laddu Gopal Poshak")).strip()
    color = str(reel_item.get("color", "")).strip()
    sku = str(reel_item.get("sku", "")).strip()
    sizes = reel_item.get("sizes") or [1, 2, 3, 4, 5, 6, 7, 8]
    size_str = f"{min(sizes)} to {max(sizes)}" if len(sizes) > 1 else str(sizes[0])
    keywords_25 = build_25_keywords(title, [c.strip() for c in color.replace(" and ", ",").split(",") if c.strip()])
    assert len(HASHTAGS_5) == 5
    assert len(keywords_25) == 25

    lines = [
        f"राधे राधे! 🙏✨ लला की हाथ से बनी प्रीमियम पोशाक — {title} ✨",
        "",
        f"🌸 Colour: {color}" if color else "🌸 Handcrafted Devotional Collection",
        "🧵 Dekhiye is poshak ke making ki sundar jhalak — Har ek moti aur phool pyaar se sajaya gaya hai!",
        f"📏 Available Sizes: {size_str} | SKU: {sku}",
        "💬 Aapko ye handmade design kaisa laga? Comment mein 'Radhe Radhe' zaroor likhein! 🙏",
        f'🛍️ Size aur order ke liye "{sku}" likh kar DM karein!',
        "",
        " ".join(HASHTAGS_5),
        "",
        "Keywords: " + ", ".join(keywords_25),
    ]
    return "\n".join(lines)


def pick_next_carousel(carousels: list[dict[str, Any]], state: dict[str, Any]) -> dict[str, Any]:
    posted_set = set(state.get("posted_carousels", []))
    pool = [c for c in carousels if c["id"] not in posted_set]
    if not pool:
        state["posted_carousels"] = []
        pool = list(carousels)
    return pool[0]


def pick_next_reel(reels_queue: list[dict[str, Any]], state: dict[str, Any]) -> dict[str, Any] | None:
    posted_set = set(state.get("posted_reels", []))
    pool = [r for r in reels_queue if r["id"] not in posted_set]
    return pool[0] if pool else None


def pick_niche_audio(state: dict[str, Any]) -> dict[str, str]:
    idx = len(state.get("posted_reels", [])) % len(NICHE_AUDIO_TRACKS)
    return NICHE_AUDIO_TRACKS[idx]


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


def publish_carousel(image_urls: list[str], caption: str, ig_user_id: str, token: str) -> str:
    if len(image_urls) < 2:
        raise ValueError("Carousel requires at least 2 images")
    children: list[str] = []
    for url in image_urls[:10]:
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


def publish_reel(
    video_path: Path,
    caption: str,
    ig_user_id: str,
    token: str,
    audio_track: dict[str, str] | None = None,
    video_url: str | None = None,
) -> str:
    # Option 1 (default): Reels carry baked-in viral Krishna bhajan audio, so pass audio_track=None unless USE_META_AUDIO=true
    file_size = video_path.stat().st_size
    used_remote_url = False
    init_res: dict[str, Any] | None = None

    if audio_track and video_url:
        url_payload: dict[str, Any] = {
            "media_type": "REELS",
            "video_url": video_url,
            "caption": caption,
            "share_to_feed": "true",
            "audio_configuration": json.dumps(
                {
                    "audio_id": audio_track["audio_id"],
                    "audio_volume": 100,
                    "video_volume": 0,
                    "should_loop_audio": True,
                }
            ),
            "access_token": token,
        }
        try:
            init_res = _graph_post(f"{ig_user_id}/media", url_payload)
            used_remote_url = True
            print(f"Attached IG Audio via video_url: {audio_track['title']} ({audio_track['audio_id']})")
        except RuntimeError as exc:
            print(f"WARN video_url + audio_configuration failed, falling back to resumable upload: {exc}")

    base_payload: dict[str, Any] = {
        "upload_type": "resumable",
        "media_type": "REELS",
        "caption": caption,
        "share_to_feed": "true",
        "access_token": token,
    }

    if init_res is None and audio_track:
        payload_with_audio = dict(base_payload)
        payload_with_audio["audio_configuration"] = json.dumps(
            {
                "audio_id": audio_track["audio_id"],
                "audio_volume": 100,
                "video_volume": 0,
                "should_loop_audio": True,
            }
        )
        try:
            init_res = _graph_post(f"{ig_user_id}/media", payload_with_audio)
            print(f"Attached IG Audio via resumable: {audio_track['title']} ({audio_track['audio_id']})")
        except RuntimeError as exc:
            print(f"WARN audio_configuration rejected, falling back to video audio: {exc}")

    if init_res is None:
        init_res = _graph_post(f"{ig_user_id}/media", base_payload)

    container_id = init_res["id"]
    if not used_remote_url:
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


def crosspost_fb_carousel(image_urls: list[str], caption: str, fb_page_id: str, token: str) -> str | None:
    """Best-effort multi-photo post to the linked Facebook Page (requires pages_manage_posts)."""
    try:
        attached: dict[str, str] = {}
        for idx, url in enumerate(image_urls[:10]):
            ph = _graph_post(
                f"{fb_page_id}/photos",
                {"url": url, "published": "false", "access_token": token},
            )
            attached[f"attached_media[{idx}]"] = json.dumps({"media_fbid": ph["id"]})
        post_data: dict[str, Any] = {"message": caption, "access_token": token, **attached}
        res = _graph_post(f"{fb_page_id}/feed", post_data)
        return str(res.get("id"))
    except Exception as exc:
        print(f"INFO Facebook Page Carousel cross-post skipped: {exc}")
        return None


def crosspost_fb_reel(video_path: Path, caption: str, fb_page_id: str, token: str) -> str | None:
    """Best-effort Reel upload to the linked Facebook Page (requires pages_manage_posts)."""
    try:
        file_size = video_path.stat().st_size
        start = _graph_post(
            f"{fb_page_id}/video_reels",
            {"upload_phase": "start", "access_token": token},
        )
        video_id = start["video_id"]
        upload_url = start.get("upload_url", f"https://rupload.facebook.com/video-upload/{GRAPH_VERSION}/{video_id}")
        headers = {
            "Authorization": f"OAuth {token}",
            "offset": "0",
            "file_size": str(file_size),
            "Content-Type": "application/octet-stream",
        }
        with video_path.open("rb") as fh:
            up = requests.post(upload_url, headers=headers, data=fh.read(), timeout=180)
        if up.status_code >= 400:
            raise RuntimeError(f"FB video upload failed ({up.status_code}): {up.text[:300]}")

        fin = _graph_post(
            f"{fb_page_id}/video_reels",
            {
                "upload_phase": "finish",
                "video_id": video_id,
                "video_state": "PUBLISHED",
                "description": caption,
                "access_token": token,
            },
        )
        return str(fin.get("video_id") or video_id)
    except Exception as exc:
        print(f"INFO Facebook Page Reel cross-post skipped: {exc}")
        return None


def _publish_daily_youtube_slot(
    state: dict[str, Any],
    now_ist: datetime,
    fallback_video: Path,
    fallback_title: str,
    fallback_desc: str,
    fallback_tags: list[str],
    fallback_id: str,
    dry_run: bool = False,
) -> str | None:
    """Publish at most 2 Shorts/day to SHRI GORI Arts YouTube (IG backlog first, then new Reels)."""
    today = now_ist.strftime("%Y-%m-%d")
    yt_history = state.setdefault("youtube_history", [])
    today_yt_count = sum(1 for item in yt_history if item.get("timestamp_ist", "").startswith(today))
    if today_yt_count >= 2:
        print(f"INFO YouTube Shorts daily limit reached ({today_yt_count}/2) for {today}.")
        return None

    posted_yt = set(state.setdefault("posted_youtube_ids", []))
    backlog = load_json(YOUTUBE_BACKLOG_PATH, [])
    chosen = None
    for b in backlog:
        bid = str(b.get("id", ""))
        bpath = BASE_DIR / str(b.get("video_path", ""))
        if bid and bid not in posted_yt and bpath.exists():
            chosen = {
                "id": bid,
                "video_path": bpath,
                "title": str(b.get("title", "Laddu Gopal Poshak Collection")),
                "description": str(b.get("description", "")),
                "tags": list(b.get("tags", [])),
                "source": str(b.get("source", "ig_backlog")),
            }
            break

    if chosen is None and fallback_id not in posted_yt and fallback_video.exists():
        chosen = {
            "id": fallback_id,
            "video_path": fallback_video,
            "title": fallback_title,
            "description": fallback_desc,
            "tags": fallback_tags,
            "source": "fresh_reel",
        }

    if chosen is None:
        print("INFO No new unposted YouTube Short candidate found.")
        return None

    print(f"=== YOUTUBE SHORTS SLOT ({today_yt_count + 1}/2) -> {chosen['id']} ({chosen['source']}) ===")
    print(f"File: {chosen['video_path'].name} | Title: {chosen['title']}")
    if dry_run:
        print("DRY RUN: YouTube Short previewed (no live upload).")
        return None

    yt_url = crosspost_youtube_short(
        chosen["video_path"],
        chosen["title"],
        chosen["description"],
        extra_tags=chosen["tags"],
        base_dir=BASE_DIR,
    )
    if yt_url:
        state["posted_youtube_ids"].append(chosen["id"])
        yt_history.append(
            {
                "timestamp_ist": datetime.now(IST).isoformat(timespec="seconds"),
                "id": chosen["id"],
                "source": chosen["source"],
                "youtube_url": yt_url,
            }
        )
        state["youtube_history"] = yt_history[-200:]
    return yt_url


def _today_completed_slots(state: dict[str, Any], now_ist: datetime) -> set[str]:
    """Return slots ('morning', 'evening') already posted today in IST."""
    today = now_ist.strftime("%Y-%m-%d")
    done: set[str] = set()
    for entry in state.get("history", []):
        ts_raw = entry.get("timestamp_ist", "")
        if not ts_raw.startswith(today):
            continue
        slot = entry.get("slot")
        if slot in ("morning", "evening"):
            done.add(slot)
            continue
        # Back-compat for entries created before explicit slot field
        try:
            dt = datetime.fromisoformat(ts_raw)
        except ValueError:
            continue
        if entry.get("mode") == "reel" and dt.hour >= 8:
            done.add("morning")
        elif entry.get("mode") in ("carousel", "highlight_reel") and dt.hour >= 19:
            done.add("evening")
        elif entry.get("mode") in ("carousel", "highlight_reel") and dt.hour >= 8:
            done.add("morning")
    return done


def main() -> int:
    parser = argparse.ArgumentParser(description="MRK Divine / Shri Gori Arts Instagram + FB Auto Poster")
    parser.add_argument("--mode", choices=["post", "carousel", "reel", "reel_or_post", "boss"], default="post")
    parser.add_argument("--dry-run", action="store_true", help="Preview only; do not call Meta API or mutate state")
    args = parser.parse_args()

    state = load_json(STATE_PATH, {"posted_carousels": [], "posted_posts": [], "posted_reels": [], "history": []})

    ig_user_id = os.getenv("IG_USER_ID", "").strip()
    ig_token = os.getenv("IG_ACCESS_TOKEN", "").strip()
    fb_page_id = os.getenv("FB_PAGE_ID", "").strip()
    is_dry = args.dry_run or (not ig_user_id or not ig_token)

    now_ist = datetime.now(IST)
    mode = args.mode
    slot_name = "manual"

    if mode == "boss":
        done_slots = _today_completed_slots(state, now_ist)
        print(f"=== BOSS WATCHDOG ({now_ist.strftime('%Y-%m-%d %H:%M IST')}) | Done today: {sorted(done_slots)} ===")
        if now_ist.hour >= 8 and "morning" not in done_slots:
            print("BOSS: Morning slot (>= 08:00 IST) pending -> running morning slot now.")
            mode = "reel_or_post"
            slot_name = "morning"
        elif now_ist.hour >= 19 and "evening" not in done_slots:
            print("BOSS: Evening slot (>= 19:00 IST) pending -> running evening Carousel now.")
            mode = "post"
            slot_name = "evening"
        else:
            print("BOSS CHECK: All due slots for today are already completed. Nothing to do.")
            return 0
    elif mode == "reel_or_post":
        slot_name = "morning"
    elif mode in ("post", "carousel"):
        slot_name = "evening"

    if mode == "reel_or_post":
        reels_queue = load_json(REELS_QUEUE_PATH, [])
        next_reel = pick_next_reel(reels_queue, state) if reels_queue else None
        if next_reel is not None:
            mode = "reel"
        else:
            print("No unposted user-supplied Reels in reels_queue.json — skipping auto-generated IG Reel.")
            yt_url = _publish_daily_youtube_slot(
                state,
                now_ist,
                BASE_DIR / "_none.mp4",
                "Shri Gori Arts Laddu Gopal Poshak",
                "",
                [],
                "",
                dry_run=is_dry,
            )
            if not is_dry:
                state.setdefault("history", []).append(
                    {
                        "timestamp_ist": datetime.now(IST).isoformat(timespec="seconds"),
                        "slot": slot_name,
                        "mode": "reel_skipped_empty_queue",
                        "youtube_url": yt_url,
                    }
                )
                state["history"] = state["history"][-200:]
                save_json(STATE_PATH, state)
            return 0
    elif mode == "carousel":
        mode = "post"

    if mode == "post":
        carousels = load_json(CAROUSELS_PATH, [])
        if not carousels:
            print("ERROR: carousels.json is empty or missing. Run build_carousels.py first.", file=sys.stderr)
            return 1

        carousel = pick_next_carousel(carousels, state)
        caption = build_carousel_caption(carousel)
        image_urls = [raw_github_url(sl["image_path"]) for sl in carousel.get("slides", []) if sl.get("image_path")]
        if len(image_urls) < 2:
            print(f"ERROR: Carousel {carousel['id']} has <2 images, skipping.", file=sys.stderr)
            return 1

        print("=== PHOTO CAROUSEL POST (NO AUTO-REEL, NO PRICE) ===")
        print(f"Design: {carousel['id']} | Theme: {carousel['theme']} | Slides: {len(image_urls)}")
        print("\nCaption:\n" + caption + "\n")

        if is_dry:
            _publish_daily_youtube_slot(
                state,
                now_ist,
                BASE_DIR / "_none.mp4",
                f"Radhe Radhe! {carousel['theme']} Laddu Gopal Poshak",
                caption,
                carousel.get("colors", []),
                "",
                dry_run=True,
            )
            print("DRY RUN: Carousel validated locally, no live Instagram/FB post was created.")
            return 0

        media_id = publish_carousel(image_urls, caption, ig_user_id, ig_token)
        fb_post_id = crosspost_fb_carousel(image_urls, caption, fb_page_id, ig_token) if fb_page_id else None
        yt_url = _publish_daily_youtube_slot(
            state,
            now_ist,
            BASE_DIR / "_none.mp4",
            f"Radhe Radhe! {carousel['theme']} Laddu Gopal Poshak",
            caption,
            carousel.get("colors", []),
            "",
            dry_run=False,
        )

        state.setdefault("posted_carousels", []).append(carousel["id"])
        state.setdefault("history", []).append(
            {
                "timestamp_ist": datetime.now(IST).isoformat(timespec="seconds"),
                "slot": slot_name,
                "mode": "carousel",
                "carousel_id": carousel["id"],
                "skus": [sl["sku"] for sl in carousel["slides"]],
                "media_id": media_id,
                "fb_post_id": fb_post_id,
                "youtube_url": yt_url,
            }
        )
        state["history"] = state["history"][-200:]
        save_json(STATE_PATH, state)
        print(f"SUCCESS: Published Carousel -> ig_media_id={media_id} | fb_post_id={fb_post_id} | yt_url={yt_url}")
        return 0

    # Real making Reels mode (from reels_queue.json) with niche devotional ig_audio
    reels_queue = load_json(REELS_QUEUE_PATH, [])
    if not reels_queue:
        print("ERROR: reels_queue.json missing. Run build_reels_queue.py first.", file=sys.stderr)
        return 1

    reel_item = pick_next_reel(reels_queue, state)
    if reel_item is None:
        print("All making Reels in reels_queue.json have been posted. Nothing to post.")
        return 0

    reel_file = BASE_DIR / reel_item["video_path"]
    if not reel_file.exists():
        print(f"ERROR: Video file missing: {reel_file}", file=sys.stderr)
        return 1

    use_meta_audio = os.getenv("USE_META_AUDIO", "").strip().lower() in ("1", "true", "yes")
    audio_track = pick_niche_audio(state) if use_meta_audio else None
    caption = build_reel_caption(reel_item)
    print("=== MAKING REEL (FROM 01 LATEST MAKING REELS) ===")
    print(f"Reel: {reel_item['sku']} | {reel_item['title']} | File: {reel_item['video_path']} ({reel_file.stat().st_size / (1024 * 1024):.2f} MB)")
    if audio_track:
        print(f"Niche Music Track: {audio_track['title']} by {audio_track['artist']} (audio_id={audio_track['audio_id']})")
    else:
        print("Audio Mode: Option 1 (Baked-in Viral Krishna Bhajan Audio)")
    print("\nCaption:\n" + caption + "\n")

    if is_dry:
        _publish_daily_youtube_slot(
            state,
            now_ist,
            reel_file,
            f"Handmade {reel_item['title']} Laddu Gopal Poshak ({reel_item['sku']})",
            caption,
            [reel_item.get("color", ""), reel_item.get("sku", "")],
            reel_item["sku"],
            dry_run=True,
        )
        print("DRY RUN: No live Reel was published.")
        return 0

    media_id = publish_reel(
        reel_file,
        caption,
        ig_user_id,
        ig_token,
        audio_track=audio_track,
        video_url=raw_github_url(reel_item["video_path"]),
    )
    fb_video_id = crosspost_fb_reel(reel_file, caption, fb_page_id, ig_token) if fb_page_id else None
    yt_title = f"Handmade {reel_item['title']} Laddu Gopal Poshak ({reel_item['sku']})"
    yt_url = _publish_daily_youtube_slot(
        state,
        now_ist,
        reel_file,
        yt_title,
        caption,
        [reel_item.get("color", ""), reel_item.get("sku", "")],
        reel_item["sku"],
        dry_run=False,
    )

    state.setdefault("posted_reels", []).append(reel_item["id"])
    state.setdefault("history", []).append(
        {
            "timestamp_ist": datetime.now(IST).isoformat(timespec="seconds"),
            "slot": slot_name,
            "mode": "reel",
            "sku": reel_item["sku"],
            "video_path": reel_item["video_path"],
            "audio": audio_track or {"mode": "baked_viral_krishna_bhajan"},
            "media_id": media_id,
            "fb_video_id": fb_video_id,
            "youtube_url": yt_url,
        }
    )
    state["history"] = state["history"][-200:]
    save_json(STATE_PATH, state)
    print(f"SUCCESS: Published reel -> ig_media_id={media_id} | fb_video_id={fb_video_id} | yt_url={yt_url}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
