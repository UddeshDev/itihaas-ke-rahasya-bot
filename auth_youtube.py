"""One-time helper: get a YouTube refresh token for the bot.

Run this on your own computer (not on GitHub):
    pip install google-auth-oauthlib
    python auth_youtube.py

It opens the browser, you log in with the Google account that owns the channel,
and it prints YT_REFRESH_TOKEN. Save the three values as GitHub secrets.
"""

import os

from google_auth_oauthlib.flow import InstalledAppFlow

SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]


def main() -> None:
    client_id = os.environ.get("YT_CLIENT_ID") or input("YT_CLIENT_ID: ").strip()
    client_secret = os.environ.get("YT_CLIENT_SECRET") or input("YT_CLIENT_SECRET: ").strip()

    client_config = {
        "installed": {
            "client_id": client_id,
            "client_secret": client_secret,
            "auth_uri": "https://accounts.google.com/o/oauth2/auth",
            "token_uri": "https://oauth2.googleapis.com/token",
            "redirect_uris": ["http://localhost"],
        }
    }
    flow = InstalledAppFlow.from_client_config(client_config, SCOPES)
    creds = flow.run_local_server(port=0, access_type="offline", prompt="consent")

    print("\n--- Copy these values into GitHub Secrets ---")
    print("YT_CLIENT_ID     =", client_id)
    print("YT_CLIENT_SECRET =", client_secret)
    print("YT_REFRESH_TOKEN =", creds.refresh_token)
    print("--------------------------------------------")


if __name__ == "__main__":
    main()
