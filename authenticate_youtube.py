#!/usr/bin/env python3
"""Authorize SGA YouTube channel OAuth token using youtube-sga client_secret.json."""

import os
import sys
from pathlib import Path
from google_auth_oauthlib.flow import InstalledAppFlow
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials

if sys.stdout.encoding != "utf-8":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube.readonly",
]

BASE_DIR = Path(__file__).resolve().parent
CLIENT_SECRET_FILE = BASE_DIR / "client_secret.json"
TOKEN_FILE = BASE_DIR / "token.json"


def authenticate() -> None:
    if not CLIENT_SECRET_FILE.exists():
        print(f"[ERROR] {CLIENT_SECRET_FILE} not found!", flush=True)
        sys.exit(1)

    creds = None
    if TOKEN_FILE.exists():
        try:
            creds = Credentials.from_authorized_user_file(str(TOKEN_FILE), SCOPES)
        except Exception:
            creds = None

    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            try:
                print("[INFO] Refreshing SGA YouTube OAuth token...", flush=True)
                creds.refresh(Request())
            except Exception:
                creds = None

        if not creds or not creds.valid:
            print("\n" + "=" * 60, flush=True)
            print("🔐 SGA (Shri Gori Arts) YouTube Authorization...", flush=True)
            print("Browser khulega -> Shri Gori Arts YouTube Gmail select karke Allow karein!", flush=True)
            print("=" * 60 + "\n", flush=True)
            flow = InstalledAppFlow.from_client_secrets_file(str(CLIENT_SECRET_FILE), SCOPES)
            creds = flow.run_local_server(
                port=0,
                prompt="consent",
                authorization_prompt_message="Kripya is link ko browser me open karke Allow karein:\n{url}",
            )

        TOKEN_FILE.write_text(creds.to_json(), encoding="utf-8")

    print("\n" + "=" * 60, flush=True)
    print("🎉 SUCCESS! SGA YouTube authenticated -> token.json saved!", flush=True)
    print("=" * 60 + "\n", flush=True)


if __name__ == "__main__":
    authenticate()
