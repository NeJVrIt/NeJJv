"""Entrypoint: starts the WebSocket relay and the Telegram bot together.

Run with:
    python -m server.main
"""

from __future__ import annotations

import asyncio
import logging

from .agent import Agent
from .config import Settings, load_settings
from .relay import AgentRelay
from .telegram_bot import run_bot

logger = logging.getLogger(__name__)


def _validate(settings: Settings) -> None:
    missing = []
    if not settings.telegram_bot_token:
        missing.append("TELEGRAM_BOT_TOKEN")
    if not settings.anthropic_api_key:
        missing.append("ANTHROPIC_API_KEY")
    if not settings.client_auth_token:
        missing.append("CLIENT_AUTH_TOKEN")
    if not settings.allowed_telegram_user_ids:
        missing.append("TELEGRAM_ALLOWED_USER_IDS")
    if missing:
        raise SystemExit(
            "Отсутствуют обязательные переменные окружения: "
            + ", ".join(missing)
            + ". Заполните .env (см. .env.example)."
        )


async def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    settings = load_settings()
    _validate(settings)

    relay = AgentRelay(settings.relay_host, settings.relay_port, settings.client_auth_token)
    await relay.start()
    logger.info(
        "Локальный клиент пока %s. Запустите client/agent_client.py на управляемом компьютере.",
        "подключен" if relay.client_connected else "не подключен",
    )

    agent = Agent(settings, relay)
    await run_bot(settings, agent)


if __name__ == "__main__":
    asyncio.run(main())
