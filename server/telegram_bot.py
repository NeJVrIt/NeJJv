"""Telegram front-end: aiogram handlers that enforce the user whitelist and
delegate actual work to the :class:`server.agent.Agent`.
"""

from __future__ import annotations

import logging
from typing import Any

from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command
from aiogram.types import Message

from .agent import Agent
from .config import Settings

logger = logging.getLogger(__name__)


def _is_authorized(settings: Settings, message: Message) -> bool:
    if not settings.allowed_telegram_user_ids:
        return False
    return message.from_user is not None and message.from_user.id in settings.allowed_telegram_user_ids


def _describe_tool_use(tool_use: Any) -> str:
    if tool_use.name == "computer":
        action = tool_use.input.get("action", "?")
        return f"\U0001f5b1 Выполняю действие на компьютере: {action}..."
    if tool_use.name == "bash":
        command = tool_use.input.get("command", "")
        return f"\U0001f4bb Выполняю команду: {command[:60]}"
    return f"\u2699\ufe0f Вызываю инструмент {tool_use.name}..."


def build_dispatcher(settings: Settings, agent: Agent) -> Dispatcher:
    dp = Dispatcher()

    @dp.message(Command("start"))
    async def cmd_start(message: Message) -> None:
        if not _is_authorized(settings, message):
            await message.answer(
                "Доступ запрещён. Узнайте свой Telegram user id командой /whoami и "
                "добавьте его в TELEGRAM_ALLOWED_USER_IDS на сервере."
            )
            return
        await message.answer(
            "Привет! Я твой универсальный ИИ-агент на базе Claude.\n\n"
            "Можно просто общаться. А если на твоём компьютере запущен "
            "локальный клиент (client/agent_client.py) — я могу управлять "
            "экраном, мышью, клавиатурой и браузером.\n\n"
            "/whoami — узнать свой Telegram user id\n"
            "/reset — очистить историю диалога"
        )

    @dp.message(Command("whoami"))
    async def cmd_whoami(message: Message) -> None:
        user_id = message.from_user.id if message.from_user else "unknown"
        await message.answer(f"Ваш Telegram user id: {user_id}")

    @dp.message(Command("reset"))
    async def cmd_reset(message: Message) -> None:
        if not _is_authorized(settings, message):
            await message.answer("Доступ запрещён.")
            return
        agent.reset_history(message.chat.id)
        await message.answer("История диалога очищена.")

    @dp.message(F.text)
    async def handle_text(message: Message) -> None:
        if not _is_authorized(settings, message):
            await message.answer(
                "Доступ запрещён. Узнайте свой Telegram user id командой /whoami и "
                "добавьте его в TELEGRAM_ALLOWED_USER_IDS на сервере."
            )
            return

        status_message = await message.answer("Думаю...")

        async def on_step(tool_use: Any) -> None:
            try:
                await status_message.edit_text(_describe_tool_use(tool_use))
            except Exception:  # noqa: BLE001 - status updates are best-effort
                pass

        try:
            reply = await agent.handle_user_message(message.chat.id, message.text, on_step=on_step)
        except Exception as exc:  # noqa: BLE001 - never let one bad turn crash the bot
            logger.exception("Agent error while handling message")
            reply = f"Произошла ошибка при обращении к Claude: {exc}"

        try:
            await status_message.delete()
        except Exception:  # noqa: BLE001
            pass
        await message.answer(reply)

    return dp


async def run_bot(settings: Settings, agent: Agent) -> None:
    bot = Bot(token=settings.telegram_bot_token)
    dp = build_dispatcher(settings, agent)
    await dp.start_polling(bot)
