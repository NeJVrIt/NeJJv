"""Local client: run this on the machine that the Telegram agent should
control (mouse, keyboard, screenshots, browser, and optionally the shell).

It connects out to the server's relay (no inbound ports needed on this
machine), authenticates with ``CLIENT_AUTH_TOKEN``, and executes whatever
commands the agent sends.

Usage:
    pip install -r client/requirements.txt
    export SERVER_WS_URL=ws://your-server-host:8765
    export CLIENT_AUTH_TOKEN=the-same-secret-as-on-the-server
    python client/agent_client.py
"""

from __future__ import annotations

import asyncio
import json
import logging
import os

import websockets

try:
    from actions import execute_action, execute_bash
except ImportError:  # allow running as `python -m client.agent_client`
    from client.actions import execute_action, execute_bash

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger("agent_client")


async def _handle_message(connection, raw_message: str, display_width: int, display_height: int) -> None:
    try:
        message = json.loads(raw_message)
    except json.JSONDecodeError:
        logger.warning("Received malformed message from server")
        return

    request_id = message.get("request_id")
    kind = message.get("kind")

    try:
        if kind == "bash":
            result = execute_bash(message.get("command", ""))
        elif kind == "computer":
            result = execute_action(message, display_width, display_height)
        else:
            raise ValueError(f"Unknown command kind: {kind!r}")
        response = {"request_id": request_id, "ok": True, **result}
    except Exception as exc:  # noqa: BLE001 - always report failures back to the agent
        logger.exception("Failed to execute command %r", message)
        response = {"request_id": request_id, "ok": False, "error": str(exc)}

    await connection.send(json.dumps(response))


async def run(server_url: str, token: str, display_width: int, display_height: int) -> None:
    backoff = 2
    while True:
        try:
            async with websockets.connect(server_url, max_size=20 * 1024 * 1024) as connection:
                await connection.send(json.dumps({"type": "hello", "token": token}))
                ack = json.loads(await connection.recv())
                if not ack.get("ok"):
                    logger.error(
                        "Сервер отклонил подключение: проверьте, что CLIENT_AUTH_TOKEN "
                        "совпадает на сервере и клиенте."
                    )
                    return

                logger.info("Подключено к серверу %s, жду команды", server_url)
                backoff = 2

                async for raw_message in connection:
                    await _handle_message(connection, raw_message, display_width, display_height)
        except (websockets.ConnectionClosed, OSError) as exc:
            logger.warning("Соединение потеряно (%s), повтор через %sс", exc, backoff)
            await asyncio.sleep(backoff)
            backoff = min(backoff * 2, 30)


def main() -> None:
    try:
        from dotenv import load_dotenv

        load_dotenv()
    except ImportError:
        pass

    server_url = os.environ.get("SERVER_WS_URL", "ws://localhost:8765")
    token = os.environ.get("CLIENT_AUTH_TOKEN", "")
    if not token:
        raise SystemExit("Переменная окружения CLIENT_AUTH_TOKEN обязательна")

    display_width = int(os.environ.get("DISPLAY_WIDTH", "1280"))
    display_height = int(os.environ.get("DISPLAY_HEIGHT", "800"))

    logger.info("Запуск локального клиента, подключение к %s", server_url)
    asyncio.run(run(server_url, token, display_width, display_height))


if __name__ == "__main__":
    main()
