#!/usr/bin/env python3
"""
One-time YouTube OAuth setup for ClawUpload.

Run locally (outside Docker):
  cd /path/to/clawupload
  PYTHONPATH=app python scripts/youtube_oauth_setup.py

Requires client_secrets.json at project root (Desktop OAuth client from Google Cloud Console).
Writes youtube_token.json — copy its contents into YOUTUBE_ACCESS_TOKEN_JSON in .env.
"""

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "app"))

from google_auth_oauthlib.flow import InstalledAppFlow  # noqa: E402
from services.youtube.scopes import SCOPES  # noqa: E402


def main() -> None:
    secrets = ROOT / "client_secrets.json"
    if not secrets.is_file():
        print(f"Missing {secrets}")
        print("Download OAuth Desktop credentials from Google Cloud Console → APIs & Services → Credentials.")
        sys.exit(1)

    print("Opening browser for YouTube OAuth consent …")
    print("Scopes:", ", ".join(SCOPES))
    flow = InstalledAppFlow.from_client_secrets_file(str(secrets), SCOPES)
    creds = flow.run_local_server(port=0)

    token_path = ROOT / "youtube_token.json"
    token_path.write_text(creds.to_json(), encoding="utf-8")
    print(f"Success. Token saved to: {token_path}")
    print("Add this one-line JSON to .env as YOUTUBE_ACCESS_TOKEN_JSON=...")


if __name__ == "__main__":
    main()
