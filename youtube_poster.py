#!/usr/bin/env python3
"""Best-effort YouTube Shorts uploader for SHRI GORI Arts Reels."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Iterable

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube.readonly",
]

DEFAULT_TAGS = [
    "shorts",
    "laddugopal",
    "laddugopalposhak",
    "kanhajidress",
    "thakurjishringar",
    "shrigoriarts",
    "mrkdivine",
    "balgopal",
    "krishnabhajan",
    "handmadeposhak",
]


def _load_youtube_service(base_dir: Path):
    token_path = base_dir / "token.json"
    if not token_path.exists():
        env_tok = os.getenv("YOUTUBE_TOKEN_JSON", "").strip()
        if env_tok:
            token_path.write_text(env_tok, encoding="utf-8")

    if not token_path.exists():
        return None

    creds = Credentials.from_authorized_user_file(str(token_path), SCOPES)
    if creds.expired and creds.refresh_token:
        creds.refresh(Request())
        token_path.write_text(creds.to_json(), encoding="utf-8")
    return build("youtube", "v3", credentials=creds)


def crosspost_youtube_short(
    video_path: Path,
    title: str,
    description: str,
    extra_tags: Iterable[str] = (),
    base_dir: Path | None = None,
) -> str | None:
    """Upload a 9:16 video MP4 to SHRI GORI Arts YouTube Shorts and return its URL."""
    root = base_dir or video_path.resolve().parent.parent
    try:
        youtube = _load_youtube_service(root)
        if youtube is None:
            print("INFO YouTube Shorts upload skipped: YOUTUBE_TOKEN_JSON / token.json not configured.")
            return None

        clean_title = f"{title.strip()} #shorts #laddugopal #shrigoriarts"
        if len(clean_title) > 95:
            clean_title = clean_title[:92].rstrip() + "..."

        yt_desc = (
            f"{description.strip()}\n\n"
            "🌐 Shop Online: https://shrigori.com\n"
            "📸 Instagram: https://www.instagram.com/shri_gori_arts/\n"
        )
        tags = list(dict.fromkeys([*DEFAULT_TAGS, *(str(t).strip() for t in extra_tags if str(t).strip())]))[:25]

        body = {
            "snippet": {
                "title": clean_title,
                "description": yt_desc,
                "tags": tags,
                "categoryId": "22",
            },
            "status": {
                "privacyStatus": "public",
                "selfDeclaredMadeForKids": False,
            },
        }
        media = MediaFileUpload(str(video_path), mimetype="video/mp4", resumable=True, chunksize=1024 * 1024 * 2)
        req = youtube.videos().insert(part="snippet,status", body=body, media_body=media)
        response = None
        while response is None:
            _, response = req.next_chunk()

        vid = response.get("id")
        url = f"https://youtube.com/shorts/{vid}"
        print(f"SUCCESS: Published YouTube Short -> {url}")
        return url
    except Exception as exc:
        print(f"WARN YouTube Shorts cross-post skipped: {exc}")
        return None
