"""OAuth2 authentication helpers for the YouTube Channel Assistant.

The channel owner must create their own OAuth client credentials in Google
Cloud Console (see README.md) and place them at ``client_secret.json`` in
this directory. This module never stores or transmits credentials anywhere
except the local ``token.json`` cache created by the OAuth flow itself.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Sequence

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.discovery import Resource

BASE_DIR = Path(__file__).resolve().parent
CLIENT_SECRETS_FILE = Path(
    os.environ.get("YT_CLIENT_SECRETS_FILE", BASE_DIR / "client_secret.json")
)
TOKEN_FILE = Path(os.environ.get("YT_TOKEN_FILE", BASE_DIR / "token.json"))

DEFAULT_SCOPES: Sequence[str] = (
    "https://www.googleapis.com/auth/youtube",
    "https://www.googleapis.com/auth/youtube.force-ssl",
    "https://www.googleapis.com/auth/yt-analytics.readonly",
)


class MissingClientSecretsError(RuntimeError):
    """Raised when the OAuth client secrets file is not configured."""


def get_credentials(scopes: Sequence[str] = DEFAULT_SCOPES) -> Credentials:
    """Return valid OAuth2 credentials, running the browser flow if needed."""
    creds: Credentials | None = None

    if TOKEN_FILE.exists():
        creds = Credentials.from_authorized_user_file(str(TOKEN_FILE), scopes)

    if creds and creds.valid:
        return creds

    if creds and creds.expired and creds.refresh_token:
        creds.refresh(Request())
        TOKEN_FILE.write_text(creds.to_json())
        return creds

    if not CLIENT_SECRETS_FILE.exists():
        raise MissingClientSecretsError(
            "client_secret.json not found. Follow the README to create OAuth "
            f"credentials and place them at {CLIENT_SECRETS_FILE}."
        )

    flow = InstalledAppFlow.from_client_secrets_file(str(CLIENT_SECRETS_FILE), scopes)
    creds = flow.run_local_server(port=0)
    TOKEN_FILE.write_text(creds.to_json())
    return creds


def get_youtube_client(scopes: Sequence[str] = DEFAULT_SCOPES) -> Resource:
    """Return an authenticated YouTube Data API v3 client."""
    creds = get_credentials(scopes)
    return build("youtube", "v3", credentials=creds)


def get_youtube_analytics_client(scopes: Sequence[str] = DEFAULT_SCOPES) -> Resource:
    """Return an authenticated YouTube Analytics API client."""
    creds = get_credentials(scopes)
    return build("youtubeAnalytics", "v2", credentials=creds)
