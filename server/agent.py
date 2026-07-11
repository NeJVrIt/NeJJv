"""Agent loop: talks to the Claude API, decides when to use the ``computer``
(and optional ``bash``) tool, and dispatches those tool calls to the local
client through the relay.
"""

from __future__ import annotations

import json
import logging
from typing import Any, Awaitable, Callable, Dict, List, Optional

import anthropic

from .config import Settings
from .relay import AgentRelay, ClientNotConnectedError

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = (
    "Ты — универсальный ИИ-ассистент, доступный через Telegram, на базе Claude. "
    "Ты можешь вести обычный диалог на любые темы. Когда пользователь просит "
    "выполнить действие на его компьютере или в браузере, используй инструмент "
    "`computer`, чтобы делать скриншоты и управлять мышью/клавиатурой на его "
    "машине. Если не уверен в текущем состоянии экрана — сначала сделай "
    "скриншот. Перед потенциально разрушительными действиями (удаление "
    "файлов, отправка сообщений, платежи и т.п.) кратко опиши, что "
    "собираешься сделать, и запроси подтверждение у пользователя."
)

OnStep = Callable[[Any], Awaitable[None]]


class Agent:
    """Holds per-chat conversation history and runs the tool-use loop."""

    def __init__(self, settings: Settings, relay: AgentRelay) -> None:
        self._settings = settings
        self._relay = relay
        self._client = anthropic.Anthropic(api_key=settings.anthropic_api_key)
        self._histories: Dict[int, List[Dict[str, Any]]] = {}

    def reset_history(self, chat_id: int) -> None:
        self._histories.pop(chat_id, None)

    def _tools(self) -> List[Dict[str, Any]]:
        tools: List[Dict[str, Any]] = [
            {
                "type": self._settings.computer_tool_type,
                "name": "computer",
                "display_width_px": self._settings.display_width,
                "display_height_px": self._settings.display_height,
                "display_number": 1,
            }
        ]
        if self._settings.enable_shell_tool:
            tools.append({"type": "bash_20250124", "name": "bash"})
        return tools

    async def handle_user_message(self, chat_id: int, text: str, on_step: Optional[OnStep] = None) -> str:
        history = self._histories.setdefault(chat_id, [])
        history.append({"role": "user", "content": text})

        for _ in range(self._settings.max_agent_steps):
            response = self._client.beta.messages.create(
                model=self._settings.claude_model,
                max_tokens=2048,
                system=SYSTEM_PROMPT,
                tools=self._tools(),
                betas=[self._settings.computer_use_beta],
                messages=history,
            )

            history.append({"role": "assistant", "content": [block.model_dump() for block in response.content]})

            tool_uses = [block for block in response.content if block.type == "tool_use"]
            if not tool_uses:
                return _extract_text(response.content)

            tool_results = []
            for tool_use in tool_uses:
                if on_step is not None:
                    await on_step(tool_use)
                result_content = await self._run_tool(tool_use)
                tool_results.append(
                    {
                        "type": "tool_result",
                        "tool_use_id": tool_use.id,
                        "content": result_content,
                    }
                )

            history.append({"role": "user", "content": tool_results})

        return "Достигнут лимит шагов агента за один запрос. Уточните задачу или напишите снова."

    async def _run_tool(self, tool_use: Any) -> List[Dict[str, Any]]:
        try:
            if tool_use.name == "computer":
                result = await self._relay.send_command({"kind": "computer", **tool_use.input})
            elif tool_use.name == "bash":
                result = await self._relay.send_command(
                    {"kind": "bash", "command": tool_use.input.get("command", "")}
                )
            else:
                return [{"type": "text", "text": f"Неизвестный инструмент: {tool_use.name}"}]
        except ClientNotConnectedError as exc:
            return [{"type": "text", "text": str(exc)}]
        except TimeoutError:
            return [{"type": "text", "text": "Команда выполнялась слишком долго и была прервана по тайм-ауту."}]

        if not result.get("ok", True):
            return [{"type": "text", "text": f"Ошибка выполнения: {result.get('error', 'unknown error')}"}]

        if "image_base64" in result:
            return [
                {
                    "type": "image",
                    "source": {
                        "type": "base64",
                        "media_type": "image/png",
                        "data": result["image_base64"],
                    },
                }
            ]

        text_result = {k: v for k, v in result.items() if k not in ("ok", "request_id")}
        return [{"type": "text", "text": json.dumps(text_result, ensure_ascii=False) if text_result else "ok"}]


def _extract_text(content_blocks: Any) -> str:
    parts = [block.text for block in content_blocks if getattr(block, "type", None) == "text"]
    return "\n".join(parts).strip() or "..."
