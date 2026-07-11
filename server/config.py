"""Runtime configuration for the Telegram AI agent server.

All settings are read from environment variables (optionally loaded from a
``.env`` file). See ``.env.example`` at the repository root for the full list
of supported variables.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import List

# Models that support the newer, richer computer-use tool version. Any model
# name containing one of these markers gets the 2025-11-24 tool/beta pair;
# everything else falls back to the original 2025-01-24 pair.
_NEW_COMPUTER_TOOL_MODEL_MARKERS = (
    "opus-4-5",
    "opus-4-6",
    "opus-4-7",
    "opus-4-8",
    "sonnet-4-6",
    "sonnet-5",
)


def _get_bool(name: str, default: bool = False) -> bool:
    value = os.environ.get(name)
    if value is None:
        return default
    return value.strip().lower() in ("1", "true", "yes", "on")


def _get_int_list(name: str) -> List[int]:
    raw = os.environ.get(name, "")
    result: List[int] = []
    for part in raw.split(","):
        part = part.strip()
        if part:
            result.append(int(part))
    return result


@dataclass
class Settings:
    telegram_bot_token: str
    anthropic_api_key: str
    allowed_telegram_user_ids: List[int]
    client_auth_token: str
    claude_model: str = "claude-sonnet-4-5"
    display_width: int = 1280
    display_height: int = 800
    relay_host: str = "0.0.0.0"
    relay_port: int = 8765
    enable_shell_tool: bool = False
    max_agent_steps: int = 24

    @property
    def uses_new_computer_tool(self) -> bool:
        return any(marker in self.claude_model for marker in _NEW_COMPUTER_TOOL_MODEL_MARKERS)

    @property
    def computer_tool_type(self) -> str:
        return "computer_20251124" if self.uses_new_computer_tool else "computer_20250124"

    @property
    def computer_use_beta(self) -> str:
        return "computer-use-2025-11-24" if self.uses_new_computer_tool else "computer-use-2025-01-24"


def load_settings() -> Settings:
    try:
        from dotenv import load_dotenv

        load_dotenv()
    except ImportError:
        pass

    return Settings(
        telegram_bot_token=os.environ.get("TELEGRAM_BOT_TOKEN", ""),
        anthropic_api_key=os.environ.get("ANTHROPIC_API_KEY", ""),
        allowed_telegram_user_ids=_get_int_list("TELEGRAM_ALLOWED_USER_IDS"),
        client_auth_token=os.environ.get("CLIENT_AUTH_TOKEN", ""),
        claude_model=os.environ.get("CLAUDE_MODEL", "claude-sonnet-4-5"),
        display_width=int(os.environ.get("DISPLAY_WIDTH", "1280")),
        display_height=int(os.environ.get("DISPLAY_HEIGHT", "800")),
        relay_host=os.environ.get("RELAY_HOST", "0.0.0.0"),
        relay_port=int(os.environ.get("RELAY_PORT", "8765")),
        enable_shell_tool=_get_bool("ENABLE_SHELL_TOOL", False),
        max_agent_steps=int(os.environ.get("MAX_AGENT_STEPS", "24")),
    )
