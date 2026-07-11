#!/usr/bin/env python3
"""Command-line interface for the YouTube Channel Assistant.

Run ``python3 cli.py --help`` for the full list of commands.
"""

from __future__ import annotations

import argparse
import json
import sys

import auth
import content_ai
import youtube_api


def _print_json(data) -> None:
    print(json.dumps(data, indent=2, ensure_ascii=False))


def cmd_list(args: argparse.Namespace) -> int:
    youtube = auth.get_youtube_client()
    items = youtube_api.list_my_videos(youtube, max_results=args.max_results)
    for item in items:
        snippet = item["snippet"]
        video_id = item["contentDetails"]["videoId"]
        print(f"{video_id}  {snippet['title']}  ({snippet['publishedAt']})")
    return 0


def cmd_upload(args: argparse.Namespace) -> int:
    youtube = auth.get_youtube_client()
    tags = [t.strip() for t in args.tags.split(",") if t.strip()] if args.tags else []
    metadata = youtube_api.VideoMetadata(
        title=args.title,
        description=args.description or "",
        tags=tags,
        privacy_status=args.privacy,
    )
    result = youtube_api.upload_video(youtube, args.file, metadata, dry_run=args.dry_run)
    _print_json(result)
    return 0


def cmd_update(args: argparse.Namespace) -> int:
    youtube = auth.get_youtube_client()
    tags = [t.strip() for t in args.tags.split(",") if t.strip()] if args.tags else None
    result = youtube_api.update_video_metadata(
        youtube,
        video_id=args.video_id,
        title=args.title,
        description=args.description,
        tags=tags,
        privacy_status=args.privacy,
        dry_run=args.dry_run,
    )
    _print_json(result)
    return 0


def cmd_comments(args: argparse.Namespace) -> int:
    youtube = auth.get_youtube_client()
    items = youtube_api.list_comments(youtube, args.video_id, max_results=args.max_results)
    for item in items:
        top = item["snippet"]["topLevelComment"]["snippet"]
        comment_id = item["snippet"]["topLevelComment"]["id"]
        print(f"{comment_id}  {top['authorDisplayName']}: {top['textDisplay']}")
    return 0


def cmd_reply(args: argparse.Namespace) -> int:
    youtube = auth.get_youtube_client()
    result = youtube_api.reply_to_comment(youtube, args.comment_id, args.text, dry_run=args.dry_run)
    _print_json(result)
    return 0


def cmd_analytics(args: argparse.Namespace) -> int:
    youtube_analytics = auth.get_youtube_analytics_client()
    result = youtube_api.get_channel_analytics(youtube_analytics, args.start_date, args.end_date)
    _print_json(result)
    return 0


def cmd_generate(args: argparse.Namespace) -> int:
    keywords = [k.strip() for k in args.keywords.split(",") if k.strip()] if args.keywords else []
    try:
        content = content_ai.generate_video_content(args.topic, keywords=keywords, model=args.model)
    except content_ai.MissingApiKeyError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    print(f"Title: {content.title}\n")
    print(f"Description:\n{content.description}\n")
    print(f"Tags: {', '.join(content.tags)}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="YouTube Channel Assistant CLI")
    sub = parser.add_subparsers(dest="command", required=True)

    p_list = sub.add_parser("list", help="List recent videos on the authenticated channel")
    p_list.add_argument("--max-results", type=int, default=10)
    p_list.set_defaults(func=cmd_list)

    p_upload = sub.add_parser("upload", help="Upload a local video file")
    p_upload.add_argument("file", help="Path to the video file")
    p_upload.add_argument("--title", required=True)
    p_upload.add_argument("--description", default="")
    p_upload.add_argument("--tags", default="", help="Comma-separated tags")
    p_upload.add_argument(
        "--privacy", default="private", choices=["private", "unlisted", "public"]
    )
    p_upload.add_argument("--dry-run", action="store_true")
    p_upload.set_defaults(func=cmd_upload)

    p_update = sub.add_parser("update", help="Update metadata of an existing video")
    p_update.add_argument("video_id")
    p_update.add_argument("--title")
    p_update.add_argument("--description")
    p_update.add_argument("--tags", help="Comma-separated tags")
    p_update.add_argument("--privacy", choices=["private", "unlisted", "public"])
    p_update.add_argument("--dry-run", action="store_true")
    p_update.set_defaults(func=cmd_update)

    p_comments = sub.add_parser("comments", help="List comments on a video")
    p_comments.add_argument("video_id")
    p_comments.add_argument("--max-results", type=int, default=20)
    p_comments.set_defaults(func=cmd_comments)

    p_reply = sub.add_parser("reply", help="Reply to a comment")
    p_reply.add_argument("comment_id")
    p_reply.add_argument("text")
    p_reply.add_argument("--dry-run", action="store_true")
    p_reply.set_defaults(func=cmd_reply)

    p_analytics = sub.add_parser("analytics", help="Fetch channel analytics for a date range")
    p_analytics.add_argument("--start-date", required=True, help="YYYY-MM-DD")
    p_analytics.add_argument("--end-date", required=True, help="YYYY-MM-DD")
    p_analytics.set_defaults(func=cmd_analytics)

    p_generate = sub.add_parser("generate", help="AI-generate a title/description/tags for a topic")
    p_generate.add_argument("--topic", required=True)
    p_generate.add_argument("--keywords", default="", help="Comma-separated keywords")
    p_generate.add_argument("--model", default="gpt-4o-mini")
    p_generate.set_defaults(func=cmd_generate)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except auth.MissingClientSecretsError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
