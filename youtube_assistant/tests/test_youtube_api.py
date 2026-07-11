import os
import sys
import unittest
from unittest.mock import MagicMock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import youtube_api  # noqa: E402


class VideoMetadataTests(unittest.TestCase):
    def test_to_resource_body_defaults(self):
        metadata = youtube_api.VideoMetadata(title="Hello")
        body = metadata.to_resource_body()
        self.assertEqual(body["snippet"]["title"], "Hello")
        self.assertEqual(body["snippet"]["description"], "")
        self.assertEqual(body["snippet"]["tags"], [])
        self.assertEqual(body["snippet"]["categoryId"], "22")
        self.assertEqual(body["status"]["privacyStatus"], "private")

    def test_to_resource_body_custom_values(self):
        metadata = youtube_api.VideoMetadata(
            title="My Video",
            description="A description",
            tags=["tag1", "tag2"],
            category_id="27",
            privacy_status="public",
        )
        body = metadata.to_resource_body()
        self.assertEqual(body["snippet"]["tags"], ["tag1", "tag2"])
        self.assertEqual(body["snippet"]["categoryId"], "27")
        self.assertEqual(body["status"]["privacyStatus"], "public")


class UploadVideoTests(unittest.TestCase):
    def test_dry_run_does_not_call_api(self):
        youtube = MagicMock()
        metadata = youtube_api.VideoMetadata(title="Test")

        result = youtube_api.upload_video(youtube, "fake.mp4", metadata, dry_run=True)

        self.assertTrue(result["dry_run"])
        self.assertEqual(result["file_path"], "fake.mp4")
        youtube.videos.assert_not_called()


class UpdateVideoMetadataTests(unittest.TestCase):
    def _make_youtube_with_existing_video(self):
        youtube = MagicMock()
        youtube.videos().list().execute.return_value = {
            "items": [
                {
                    "id": "abc123",
                    "snippet": {
                        "title": "Old title",
                        "description": "Old description",
                        "tags": ["old"],
                        "categoryId": "22",
                    },
                    "status": {"privacyStatus": "private"},
                }
            ]
        }
        return youtube

    def test_raises_when_video_not_found(self):
        youtube = MagicMock()
        youtube.videos().list().execute.return_value = {"items": []}

        with self.assertRaises(ValueError):
            youtube_api.update_video_metadata(youtube, video_id="missing", title="New")

    def test_dry_run_merges_fields_without_calling_update(self):
        youtube = self._make_youtube_with_existing_video()

        result = youtube_api.update_video_metadata(
            youtube,
            video_id="abc123",
            title="New title",
            tags=["new", "tags"],
            dry_run=True,
        )

        body = result["body"]
        self.assertEqual(body["snippet"]["title"], "New title")
        self.assertEqual(body["snippet"]["description"], "Old description")
        self.assertEqual(body["snippet"]["tags"], ["new", "tags"])
        self.assertEqual(body["status"]["privacyStatus"], "private")
        youtube.videos().update.assert_not_called()


class ListMyVideosTests(unittest.TestCase):
    def test_returns_empty_list_when_no_channel(self):
        youtube = MagicMock()
        youtube.channels().list().execute.return_value = {"items": []}

        result = youtube_api.list_my_videos(youtube)

        self.assertEqual(result, [])

    def test_uses_uploads_playlist_id(self):
        youtube = MagicMock()
        youtube.channels().list().execute.return_value = {
            "items": [
                {"contentDetails": {"relatedPlaylists": {"uploads": "UUplaylist123"}}}
            ]
        }
        youtube.playlistItems().list().execute.return_value = {
            "items": [{"snippet": {"title": "Video 1"}}]
        }

        result = youtube_api.list_my_videos(youtube, max_results=5)

        self.assertEqual(result, [{"snippet": {"title": "Video 1"}}])
        _, kwargs = youtube.playlistItems().list.call_args
        self.assertEqual(kwargs["playlistId"], "UUplaylist123")
        self.assertEqual(kwargs["maxResults"], 5)


class ReplyToCommentTests(unittest.TestCase):
    def test_dry_run_builds_expected_body(self):
        youtube = MagicMock()

        result = youtube_api.reply_to_comment(youtube, "parent1", "Thanks!", dry_run=True)

        self.assertEqual(
            result["body"],
            {"snippet": {"parentId": "parent1", "textOriginal": "Thanks!"}},
        )
        youtube.comments.assert_not_called()


if __name__ == "__main__":
    unittest.main()
