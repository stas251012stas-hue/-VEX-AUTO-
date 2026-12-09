from __future__ import annotations

import json
from pathlib import Path

from google_auth_oauthlib.flow import InstalledAppFlow

ROOT = Path(__file__).resolve().parents[1]
CLIENT_FILE = ROOT / "client_secret.json"
TOKEN_FILE = ROOT / ".secrets" / "token.json"
SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube.readonly",
]


def main() -> None:
    if not CLIENT_FILE.exists():
        raise SystemExit("Place the downloaded Google Desktop OAuth JSON at client_secret.json first.")
    flow = InstalledAppFlow.from_client_secrets_file(str(CLIENT_FILE), SCOPES)
    credentials = flow.run_local_server(port=0, access_type="offline", prompt="consent")
    if not credentials.refresh_token:
        raise SystemExit("Google returned no refresh token. Revoke the old grant and authorize again.")
    TOKEN_FILE.parent.mkdir(parents=True, exist_ok=True)
    TOKEN_FILE.write_text(json.dumps({
        "client_id": credentials.client_id,
        "client_secret": credentials.client_secret,
        "refresh_token": credentials.refresh_token,
        "token_uri": credentials.token_uri,
    }, indent=2) + "\n", encoding="utf-8")
    print(f"OAuth details saved locally at {TOKEN_FILE}. No token values were printed.")


if __name__ == "__main__":
    main()
