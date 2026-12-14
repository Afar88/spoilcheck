"""uAgents chat-protocol handler test with a fake Context (no network)."""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from uuid import uuid4

from uagents_core.contrib.protocols.chat import ChatAcknowledgement, ChatMessage, MetadataContent, TextContent

from spoilcheck import agent as agent_mod
from spoilcheck.service import Spoilcheck

from .conftest import NOW, weather_at


class FakeStorage:
    def __init__(self) -> None:
        self.data: dict[str, object] = {}

    def get(self, key: str):
        return self.data.get(key)

    def set(self, key: str, value) -> None:
        self.data[key] = value


class FakeCtx:
    def __init__(self) -> None:
        self.sent: list[tuple[str, object]] = []
        self.storage = FakeStorage()

    async def send(self, to: str, msg: object) -> None:
        self.sent.append((to, msg))


def test_chat_handler_acks_replies_and_stores_session(monkeypatch, settings):
    monkeypatch.setattr(agent_mod, "service", Spoilcheck(settings, weather_fn=lambda l, t: weather_at(28), now_fn=lambda tz: NOW))
    ctx = FakeCtx()
    msg = ChatMessage(timestamp=datetime.now(timezone.utc), msg_id=uuid4(),
                      content=[TextContent(type="text", text="Power went off at 2pm in Lagos. Stew in the fridge.")])
    asyncio.run(agent_mod.handle_chat(ctx, "agent1qsender", msg))

    assert isinstance(ctx.sent[0][1], ChatAcknowledgement)
    reply = ctx.sent[1][1]
    assert isinstance(reply, ChatMessage)
    texts = [c.text for c in reply.content if isinstance(c, TextContent)]
    assert "KEEP until 18:00" in texts[0]
    assert any(isinstance(c, MetadataContent) for c in reply.content)
    assert ctx.storage.get("session:agent1qsender")


def test_agent_publishes_chat_protocol():
    assert agent_mod.chat_proto.spec.name == "AgentChatProtocol"
    assert agent_mod.agent.address.startswith("agent1")
