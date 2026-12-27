"""
A2A client adapter for calling external agents (Phase 12).

Graceful degradation: timeouts, retries and a per-endpoint circuit breaker.
Callers catch ``A2AError`` and fall back to local agents.
"""

from __future__ import annotations

import time

import httpx

from app.a2a.agent_card import validate_agent_card
from app.a2a.schemas import DataPart, JSONRPCRequest, Message, Task, TaskState
from app.config import settings


class A2AError(Exception):
    pass


class CircuitBreaker:
    def __init__(self, threshold: int = 3, cooldown: float = 30.0):
        self.threshold = threshold
        self.cooldown = cooldown
        self.failures: dict[str, int] = {}
        self.opened_at: dict[str, float] = {}

    def allow(self, key: str) -> bool:
        opened = self.opened_at.get(key)
        if opened is None:
            return True
        if time.monotonic() - opened > self.cooldown:
            self.opened_at.pop(key, None)
            self.failures[key] = self.threshold - 1  # half-open: one trial call
            return True
        return False

    def success(self, key: str) -> None:
        self.failures.pop(key, None)
        self.opened_at.pop(key, None)

    def failure(self, key: str) -> None:
        self.failures[key] = self.failures.get(key, 0) + 1
        if self.failures[key] >= self.threshold:
            self.opened_at[key] = time.monotonic()


breaker = CircuitBreaker()


class A2AClient:
    def __init__(
        self,
        base_url: str,
        api_key: str | None = None,
        timeout: float | None = None,
        transport: httpx.AsyncBaseTransport | None = None,
        retries: int = 1,
    ):
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.timeout = timeout or settings.a2a_timeout_seconds
        self.transport = transport or _test_transports.get(self.base_url)
        self.retries = retries

    @classmethod
    def from_registry_entry(cls, entry: dict, transport=None) -> "A2AClient":
        api_key = None
        if entry.get("api_key_encrypted"):
            from app.memory.crypto import decrypt

            api_key = decrypt(entry["api_key_encrypted"])
        return cls(
            entry["base_url"],
            api_key,
            transport=transport or _test_transports.get(entry["base_url"]),
        )

    def _client(self) -> httpx.AsyncClient:
        headers = {"X-API-Key": self.api_key} if self.api_key else {}
        return httpx.AsyncClient(
            base_url=self.base_url,
            timeout=self.timeout,
            headers=headers,
            transport=self.transport,
        )

    async def fetch_card(self) -> dict:
        try:
            async with self._client() as client:
                resp = await client.get("/.well-known/agent-card.json")
                resp.raise_for_status()
                data = resp.json()
        except (httpx.HTTPError, ValueError) as exc:
            raise A2AError(f"Could not fetch agent card: {exc}") from exc
        validate_agent_card(data, self.base_url)
        return data

    async def send_message(self, message: Message) -> Task:
        key = self.base_url
        if not breaker.allow(key):
            raise A2AError("Circuit open — external agent recently failing")
        rpc = JSONRPCRequest(
            method="message/send", params={"message": message.model_dump(mode="json")}
        )
        last: Exception | None = None
        for _ in range(self.retries + 1):
            try:
                async with self._client() as client:
                    resp = await client.post("/", json=rpc.model_dump(mode="json"))
                    resp.raise_for_status()
                    body = resp.json()
                if "error" in body:
                    raise A2AError(f"Remote error: {body['error'].get('message')}")
                task = Task.model_validate(body["result"])
                breaker.success(key)
                return task
            except (httpx.HTTPError, ValueError, KeyError) as exc:
                last = exc
        breaker.failure(key)
        raise A2AError(f"External agent unavailable: {last}")

    async def run_skill(self, skill: str, data: dict) -> dict:
        message = Message(
            role="user",
            parts=[DataPart(data={"skill": skill, **data})],
            metadata={"skill": skill},
        )
        task = await self.send_message(message)
        if task.status.state != TaskState.COMPLETED:
            raise A2AError(f"Task ended in state {task.status.state.value}")
        for artifact in task.artifacts:
            for part in artifact.parts:
                if isinstance(part, DataPart):
                    return part.data
        raise A2AError("Task returned no data artifact")


# Test hook: base_url -> in-process ASGI transport (lets tests run the
# external agent without a network).
_test_transports: dict[str, httpx.AsyncBaseTransport] = {}


def register_test_transport(
    base_url: str, transport: httpx.AsyncBaseTransport | None
) -> None:
    if transport is None:
        _test_transports.pop(base_url, None)
    else:
        _test_transports[base_url] = transport
