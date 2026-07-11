import json
import os
import sys
import unittest
from unittest.mock import MagicMock, patch

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import content_ai  # noqa: E402


class GenerateVideoContentTests(unittest.TestCase):
    def test_raises_without_api_key(self):
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaises(content_ai.MissingApiKeyError):
                content_ai.generate_video_content("Some topic")

    @patch("openai.OpenAI")
    def test_generates_content_from_llm_response(self, mock_openai_cls):
        mock_client = MagicMock()
        mock_openai_cls.return_value = mock_client

        payload = {
            "title": "Amazing iPhone Review",
            "description": "Full breakdown of the new iPhone.\nSubscribe for more!",
            "tags": ["iphone", "review", "tech"],
        }
        mock_message = MagicMock()
        mock_message.content = json.dumps(payload)
        mock_choice = MagicMock()
        mock_choice.message = mock_message
        mock_completion = MagicMock()
        mock_completion.choices = [mock_choice]
        mock_client.chat.completions.create.return_value = mock_completion

        with patch.dict(os.environ, {"OPENAI_API_KEY": "test-key"}):
            result = content_ai.generate_video_content(
                "iPhone review", keywords=["iphone", "review"]
            )

        self.assertEqual(result.title, payload["title"])
        self.assertEqual(result.description, payload["description"])
        self.assertEqual(result.tags, payload["tags"])

        _, kwargs = mock_client.chat.completions.create.call_args
        self.assertIn("iPhone review", kwargs["messages"][1]["content"])
        self.assertIn("iphone, review", kwargs["messages"][1]["content"])


if __name__ == "__main__":
    unittest.main()
