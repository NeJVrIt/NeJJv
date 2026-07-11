"""WebSocket relay that connects the agent loop (running on the server) with
the local client (running on the user's controlled machine).

The local client always initiates the outbound connection to the relay, so
the user's machine does not need a public IP address or open inbound ports -
only the server needs to be reachable by the client.
"""

from __future__ import annotations

import asyncio
import json
import logging
import uuid
from typing import Any, Dict, Optional

import websockets
from websockets.asyncio.server import ServerConnection, serve

logger = logging.getLogger(__name__)


class ClientNotConnectedError(RuntimeError):
    """Raised when a command is sent but no local client is currently connected."""


class AgentRelay:
    """Single-client WebSocket relay with request/response correlation."""

    def __init__(self, host: str, port: int, auth_token: str) -> None:
        self._host = host
        self._port = port
        self._auth_token = auth_token
        self._server: Optional[Any] = None
        self._connection: Optional[ServerConnection] = None
        self._pending: Dict[str, asyncio.Future] = {}

    @property
    def client_connected(self) -> bool:
        return self._connection is not None

    async def start(self) -> None:
        self._server = await serve(self._handle_connection, self._host, self._port, max_size=20 * 1024 * 1024)
        logger.info("Relay listening on %s:%s", self._host, self._port)

    async def stop(self) -> None:
        if self._server is not None:
            self._server.close()
            await self._server.wait_closed()

    async def _handle_connection(self, connection: ServerConnection) -> None:
        if not await self._authenticate(connection):
            return

        if self._connection is not None:
            logger.warning("A new local client connected; closing the previous connection")
            await self._connection.close()

        self._connection = connection
        logger.info("Local client connected and authenticated")

        try:
            async for raw_message in connection:
                await self._on_client_message(raw_message)
        except websockets.ConnectionClosed:
            pass
        finally:
            if self._connection is connection:
                self._connection = None
            logger.info("Local client disconnected")

    async def _authenticate(self, connection: ServerConnection) -> bool:
        try:
            raw = await asyncio.wait_for(connection.recv(), timeout=15)
        except (asyncio.TimeoutError, websockets.ConnectionClosed):
            await connection.close()
            return False

        try:
            hello = json.loads(raw)
        except json.JSONDecodeError:
            await connection.close()
            return False

        if hello.get("type") != "hello" or hello.get("token") != self._auth_token:
            logger.warning("Rejected client handshake: invalid type or token")
            await connection.send(json.dumps({"type": "hello_ack", "ok": False}))
            await connection.close()
            return False

        await connection.send(json.dumps({"type": "hello_ack", "ok": True}))
        return True

    async def _on_client_message(self, raw_message: Any) -> None:
        try:
            message = json.loads(raw_message)
        except json.JSONDecodeError:
            logger.warning("Received malformed message from local client")
            return

        request_id = message.get("request_id")
        future = self._pending.pop(request_id, None)
        if future is not None and not future.done():
            future.set_result(message)

    async def send_command(self, action: Dict[str, Any], timeout: float = 30.0) -> Dict[str, Any]:
        """Send a command to the connected local client and await its response.

        Raises ``ClientNotConnectedError`` if no client is connected, and
        ``asyncio.TimeoutError`` if the client does not respond in time.
        """
        connection = self._connection
        if connection is None:
            raise ClientNotConnectedError(
                "Локальный клиент не подключен. Запустите client/agent_client.py "
                "на компьютере, который должен управляться агентом."
            )

        request_id = uuid.uuid4().hex
        future: asyncio.Future = asyncio.get_event_loop().create_future()
        self._pending[request_id] = future

        payload = {"type": "command", "request_id": request_id, **action}
        try:
            await connection.send(json.dumps(payload))
        except websockets.ConnectionClosed as exc:
            self._pending.pop(request_id, None)
            raise ClientNotConnectedError("Локальный клиент отключился во время отправки команды") from exc

        try:
            return await asyncio.wait_for(future, timeout=timeout)
        except asyncio.TimeoutError:
            self._pending.pop(request_id, None)
            raise
