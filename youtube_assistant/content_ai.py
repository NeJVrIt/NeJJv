"""AI-assisted generation of video titles, descriptions and tags.

Uses the OpenAI Chat Completions API. Requires the ``OPENAI_API_KEY``
environment variable. This module is intentionally decoupled from the
YouTube API modules so it can be swapped for any other LLM provider.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass


class MissingApiKeyError(RuntimeError):
    """Raised when OPENAI_API_KEY is not configured."""


@dataclass
class GeneratedContent:
    title: str
    description: str
    tags: list[str]


_SYSTEM_PROMPT = (
    "You are an expert YouTube growth strategist and copywriter. Given a "
    "video topic and optional keywords, produce a compelling, click-worthy "
    "but non-clickbait title (max 70 characters), a rich SEO-friendly "
    "description (3-5 short paragraphs, include a call to action to "
    "subscribe), and 8-15 relevant tags. Respond ONLY with a JSON object "
    "with keys: title, description, tags (a list of strings)."
)


def _build_client():
    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        raise MissingApiKeyError(
            "OPENAI_API_KEY is not set. Export it before using the 'generate' command."
        )
    from openai import OpenAI  # local import so the module is optional

    return OpenAI(api_key=api_key)


def generate_video_content(
    topic: str,
    keywords: list[str] | None = None,
    model: str = "gpt-4o-mini",
) -> GeneratedContent:
    """Generate a title/description/tags for a video topic using an LLM."""
    client = _build_client()
    keywords = keywords or []

    user_prompt = f"Topic: {topic}\nKeywords: {', '.join(keywords) if keywords else '(none provided)'}"

    completion = client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": _SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt},
        ],
        response_format={"type": "json_object"},
        temperature=0.7,
    )

    payload = json.loads(completion.choices[0].message.content)
    return GeneratedContent(
        title=payload["title"],
        description=payload["description"],
        tags=list(payload.get("tags", [])),
    )
