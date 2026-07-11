"""Thin, testable wrapper around the YouTube Data & Analytics APIs.

Every function accepts an already-authenticated client (see ``auth.py``) so
that unit tests can pass in a fake/mock client instead of hitting the real
network.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Iterable

from googleapiclient.http import MediaFileUpload


@dataclass
class VideoMetadata:
    title: str
    description: str = ""
    tags: list[str] = field(default_factory=list)
    category_id: str = "22"  # "People & Blogs" by default
    privacy_status: str = "private"

    def to_resource_body(self) -> dict[str, Any]:
        return {
            "snippet": {
                "title": self.title,
                "description": self.description,
                "tags": self.tags,
                "categoryId": self.category_id,
            },
            "status": {"privacyStatus": self.privacy_status},
        }


def upload_video(
    youtube: Any,
    file_path: str,
    metadata: VideoMetadata,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Upload a local video file to the authenticated channel."""
    body = metadata.to_resource_body()

    if dry_run:
        return {"dry_run": True, "file_path": file_path, "body": body}

    media = MediaFileUpload(file_path, chunksize=-1, resumable=True)
    request = youtube.videos().insert(
        part="snippet,status", body=body, media_body=media
    )
    response = None
    while response is None:
        _, response = request.next_chunk()
    return response


def update_video_metadata(
    youtube: Any,
    video_id: str,
    title: str | None = None,
    description: str | None = None,
    tags: Iterable[str] | None = None,
    privacy_status: str | None = None,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Patch title/description/tags/privacy on an existing video."""
    current = (
        youtube.videos()
        .list(part="snippet,status", id=video_id)
        .execute()
    )
    items = current.get("items", [])
    if not items:
        raise ValueError(f"No video found with id={video_id!r}")

    video = items[0]
    snippet = video["snippet"]
    status = video["status"]

    if title is not None:
        snippet["title"] = title
    if description is not None:
        snippet["description"] = description
    if tags is not None:
        snippet["tags"] = list(tags)
    if privacy_status is not None:
        status["privacyStatus"] = privacy_status

    body = {"id": video_id, "snippet": snippet, "status": status}

    if dry_run:
        return {"dry_run": True, "body": body}

    return youtube.videos().update(part="snippet,status", body=body).execute()


def list_my_videos(youtube: Any, max_results: int = 10) -> list[dict[str, Any]]:
    """List the most recent videos uploaded to the authenticated channel."""
    channels_response = youtube.channels().list(part="contentDetails", mine=True).execute()
    items = channels_response.get("items", [])
    if not items:
        return []

    uploads_playlist_id = items[0]["contentDetails"]["relatedPlaylists"]["uploads"]

    playlist_response = (
        youtube.playlistItems()
        .list(part="snippet,contentDetails", playlistId=uploads_playlist_id, maxResults=max_results)
        .execute()
    )
    return playlist_response.get("items", [])


def list_comments(youtube: Any, video_id: str, max_results: int = 20) -> list[dict[str, Any]]:
    """List top-level comment threads on a video."""
    response = (
        youtube.commentThreads()
        .list(part="snippet", videoId=video_id, maxResults=max_results, order="time")
        .execute()
    )
    return response.get("items", [])


def reply_to_comment(
    youtube: Any, parent_comment_id: str, text: str, dry_run: bool = False
) -> dict[str, Any]:
    """Reply to an existing top-level comment."""
    body = {"snippet": {"parentId": parent_comment_id, "textOriginal": text}}

    if dry_run:
        return {"dry_run": True, "body": body}

    return youtube.comments().insert(part="snippet", body=body).execute()


def get_channel_analytics(
    youtube_analytics: Any,
    start_date: str,
    end_date: str,
    metrics: str = "views,estimatedMinutesWatched,subscribersGained,likes,comments",
) -> dict[str, Any]:
    """Fetch aggregate channel analytics for a date range (YYYY-MM-DD)."""
    return (
        youtube_analytics.reports()
        .query(
            ids="channel==MINE",
            startDate=start_date,
            endDate=end_date,
            metrics=metrics,
            dimensions="day",
            sort="day",
        )
        .execute()
    )
