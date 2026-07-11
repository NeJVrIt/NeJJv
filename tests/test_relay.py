"""Tests for the WebSocket relay that connects the agent loop with the local
client. Runs a real relay server on localhost with a fake client attached
over an actual WebSocket connection - no external services required.
"""

from __future__ import annotations

import asyncio
import json

import pytest
import websockets

from server.relay import AgentRelay, ClientNotConnectedError

AUTH_TOKEN = "test-secret-token"


async def _start_relay() -> AgentRelay:
    relay = AgentRelay(host="127.0.0.1", port=0, auth_token=AUTH_TOKEN)
    await relay.start()
    return relay


def _relay_port(relay: AgentRelay) -> int:
    return relay._server.sockets[0].getsockname()[1]  # noqa: SLF001 - test-only introspection


@pytest.mark.asyncio
async def test_send_command_without_client_raises() -> None:
    relay = await _start_relay()
    try:
        with pytest.raises(ClientNotConnectedError):
            await relay.send_command({"kind": "computer", "action": "screenshot"})
    finally:
        await relay.stop()


@pytest.mark.asyncio
async def test_invalid_token_is_rejected() -> None:
    relay = await _start_relay()
    try:
        uri = f"ws://127.0.0.1:{_relay_port(relay)}"
        async with websockets.connect(uri) as connection:
            await connection.send(json.dumps({"type": "hello", "token": "wrong-token"}))
            ack = json.loads(await connection.recv())
            assert ack == {"type": "hello_ack", "ok": False}
        assert relay.client_connected is False
    finally:
        await relay.stop()


@pytest.mark.asyncio
async def test_command_round_trip_with_fake_client() -> None:
    relay = await _start_relay()
    try:
        uri = f"ws://127.0.0.1:{_relay_port(relay)}"

        async with websockets.connect(uri) as connection:
            await connection.send(json.dumps({"type": "hello", "token": AUTH_TOKEN}))
            ack = json.loads(await connection.recv())
            assert ack == {"type": "hello_ack", "ok": True}

            # Give the server a moment to register the connection.
            for _ in range(20):
                if relay.client_connected:
                    break
                await asyncio.sleep(0.05)
            assert relay.client_connected is True

            async def fake_client_loop() -> None:
                raw = await connection.recv()
                command = json.loads(raw)
                assert command["type"] == "command"
                assert command["kind"] == "computer"
                assert command["action"] == "screenshot"
                await connection.send(
                    json.dumps(
                        {
                            "request_id": command["request_id"],
                            "ok": True,
                            "image_base64": "ZmFrZS1wbmc=",
                        }
                    )
                )

            client_task = asyncio.create_task(fake_client_loop())
            result = await relay.send_command({"kind": "computer", "action": "screenshot"}, timeout=5)
            await client_task

            assert result["ok"] is True
            assert result["image_base64"] == "ZmFrZS1wbmc="
    finally:
        await relay.stop()


@pytest.mark.asyncio
async def test_command_times_out_when_client_does_not_respond() -> None:
    relay = await _start_relay()
    try:
        uri = f"ws://127.0.0.1:{_relay_port(relay)}"

        async with websockets.connect(uri) as connection:
            await connection.send(json.dumps({"type": "hello", "token": AUTH_TOKEN}))
            await connection.recv()

            for _ in range(20):
                if relay.client_connected:
                    break
                await asyncio.sleep(0.05)

            with pytest.raises(asyncio.TimeoutError):
                await relay.send_command({"kind": "computer", "action": "screenshot"}, timeout=0.2)
    finally:
        await relay.stop()
