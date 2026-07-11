"""Tests for the agent tool-use loop, with the Anthropic API mocked out so
no network access or real API key is required.
"""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any, Dict, List

import pytest

from server.agent import Agent
from server.config import Settings
from server.relay import ClientNotConnectedError


class FakeBlock(SimpleNamespace):
    def model_dump(self) -> Dict[str, Any]:
        return dict(self.__dict__)


def _text_response(text: str) -> SimpleNamespace:
    return SimpleNamespace(content=[FakeBlock(type="text", text=text)])


def _tool_use_response(tool_use_id: str, name: str, tool_input: Dict[str, Any]) -> SimpleNamespace:
    return SimpleNamespace(content=[FakeBlock(type="tool_use", id=tool_use_id, name=name, input=tool_input)])


def _make_settings(**overrides: Any) -> Settings:
    defaults = dict(
        telegram_bot_token="test-bot-token",
        anthropic_api_key="test-api-key",
        allowed_telegram_user_ids=[1],
        client_auth_token="test-client-token",
        max_agent_steps=5,
    )
    defaults.update(overrides)
    return Settings(**defaults)


class FakeRelay:
    def __init__(self, responses: List[Dict[str, Any]] | None = None, error: Exception | None = None) -> None:
        self.calls: List[Dict[str, Any]] = []
        self._responses = responses or []
        self._error = error

    async def send_command(self, action: Dict[str, Any], timeout: float = 30.0) -> Dict[str, Any]:
        self.calls.append(action)
        if self._error is not None:
            raise self._error
        if self._responses:
            return self._responses.pop(0)
        return {"ok": True}


@pytest.mark.asyncio
async def test_plain_conversation_returns_text_without_tool_calls() -> None:
    settings = _make_settings()
    relay = FakeRelay()
    agent = Agent(settings, relay)
    agent._client.beta.messages.create = lambda **kwargs: _text_response("Привет! Как дела?")

    reply = await agent.handle_user_message(chat_id=1, text="Привет")

    assert reply == "Привет! Как дела?"
    assert relay.calls == []


@pytest.mark.asyncio
async def test_computer_tool_use_is_dispatched_to_relay() -> None:
    settings = _make_settings()
    relay = FakeRelay(responses=[{"ok": True, "image_base64": "ZmFrZQ=="}])
    agent = Agent(settings, relay)

    calls = {"count": 0}

    def fake_create(**kwargs: Any) -> SimpleNamespace:
        calls["count"] += 1
        if calls["count"] == 1:
            return _tool_use_response("tu_1", "computer", {"action": "screenshot"})
        return _text_response("Вот скриншот твоего экрана.")

    agent._client.beta.messages.create = fake_create

    reply = await agent.handle_user_message(chat_id=1, text="сделай скриншот")

    assert reply == "Вот скриншот твоего экрана."
    assert relay.calls == [{"kind": "computer", "action": "screenshot"}]


@pytest.mark.asyncio
async def test_missing_local_client_is_reported_back_to_claude_not_raised() -> None:
    settings = _make_settings()
    relay = FakeRelay(error=ClientNotConnectedError("Локальный клиент не подключен."))
    agent = Agent(settings, relay)

    calls = {"count": 0}

    def fake_create(**kwargs: Any) -> SimpleNamespace:
        calls["count"] += 1
        if calls["count"] == 1:
            return _tool_use_response("tu_1", "computer", {"action": "screenshot"})
        # Second call: Claude sees the tool_result explaining the client is
        # offline and produces a final user-facing message about it.
        tool_result_content = kwargs["messages"][-1]["content"][0]["content"][0]["text"]
        assert "не подключен" in tool_result_content
        return _text_response("Похоже, локальный клиент не подключен к серверу.")

    agent._client.beta.messages.create = fake_create

    reply = await agent.handle_user_message(chat_id=1, text="сделай скриншот")

    assert reply == "Похоже, локальный клиент не подключен к серверу."
    assert calls["count"] == 2


@pytest.mark.asyncio
async def test_agent_stops_after_max_steps() -> None:
    settings = _make_settings(max_agent_steps=3)
    relay = FakeRelay()
    agent = Agent(settings, relay)
    agent._client.beta.messages.create = lambda **kwargs: _tool_use_response(
        "tu_x", "computer", {"action": "screenshot"}
    )

    reply = await agent.handle_user_message(chat_id=1, text="бесконечный цикл")

    assert "лимит" in reply.lower()
    assert len(relay.calls) == 3


@pytest.mark.asyncio
async def test_bash_tool_disabled_by_default() -> None:
    settings = _make_settings()
    assert settings.enable_shell_tool is False
    relay = FakeRelay()
    agent = Agent(settings, relay)

    tool_names = [tool["name"] for tool in agent._tools()]
    assert "bash" not in tool_names
    assert "computer" in tool_names


@pytest.mark.asyncio
async def test_bash_tool_enabled_when_configured() -> None:
    settings = _make_settings(enable_shell_tool=True)
    relay = FakeRelay(responses=[{"ok": True, "stdout": "hi\n", "stderr": "", "exit_code": 0}])
    agent = Agent(settings, relay)

    calls = {"count": 0}

    def fake_create(**kwargs: Any) -> SimpleNamespace:
        calls["count"] += 1
        if calls["count"] == 1:
            return _tool_use_response("tu_1", "bash", {"command": "echo hi"})
        return _text_response("Команда выполнена.")

    agent._client.beta.messages.create = fake_create

    reply = await agent.handle_user_message(chat_id=1, text="выполни echo hi")

    assert reply == "Команда выполнена."
    assert relay.calls == [{"kind": "bash", "command": "echo hi"}]
