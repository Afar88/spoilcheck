"""Spoilcheck as a Fetch.ai uAgent speaking the Agent Chat Protocol.

Docs followed (fetched 2026-12-14):
- Agent Chat Protocol: https://innovationlab.fetch.ai/resources/docs/agent-communication/agent-chat-protocol
- ASI:One Interactive Cards: https://innovationlab.fetch.ai/resources/docs/interactive-cards/asi-interactive-cards

Run locally with a mailbox so Agentverse / ASI:One can reach it:
    python -m spoilcheck.agent
then open the Agent Inspector link printed in the logs and connect the mailbox.
"""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from uagents import Agent, Context, Protocol
from uagents_core.contrib.protocols.chat import (
    ChatAcknowledgement,
    ChatMessage,
    EndSessionContent,
    MetadataContent,
    StartSessionContent,
    TextContent,
    chat_protocol_spec,
)

from .config import load_settings
from .formatter import HELP_TEXT, TAGLINE
from .service import Reply, Spoilcheck

log = logging.getLogger(__name__)
settings = load_settings()
service = Spoilcheck(settings)

_README = Path(__file__).resolve().parent.parent / "README.md"

agent = Agent(
    name=settings.agent_name,
    seed=settings.agent_seed,  # set AGENT_SEED so the address stays the same across restarts
    port=settings.agent_port,
    mailbox=True,
    description=f"Spoilcheck: {TAGLINE} Sorts your food into EAT NOW / RE-BOIL / KEEP / THROW AWAY with deadlines during power cuts in hot weather.",
    readme_path=str(_README) if _README.exists() else None,
    publish_agent_details=True,
)

chat_proto = Protocol(spec=chat_protocol_spec)


def _session_key(sender: str) -> str:
    return f"session:{sender}"


def build_message(reply: Reply) -> ChatMessage:
    content: list = [TextContent(type="text", text=reply.text)]
    if reply.card:
        content.append(MetadataContent(type="metadata", metadata=reply.card))
    if reply.end_session:
        content.append(EndSessionContent(type="end-session"))
    return ChatMessage(timestamp=datetime.now(timezone.utc), msg_id=uuid4(), content=content)


@chat_proto.on_message(ChatMessage)
async def handle_chat(ctx: Context, sender: str, msg: ChatMessage) -> None:
    await ctx.send(sender, ChatAcknowledgement(timestamp=datetime.now(timezone.utc), acknowledged_msg_id=msg.msg_id))

    texts: list[str] = []
    started = False
    for item in msg.content:
        if isinstance(item, StartSessionContent):
            started = True
        elif isinstance(item, EndSessionContent):
            ctx.storage.set(_session_key(sender), None)
        elif isinstance(item, TextContent) and item.text.strip():
            texts.append(item.text)

    if not texts:
        if started:
            await ctx.send(sender, build_message(Reply(text=HELP_TEXT, card=None, session=None)))
        return

    session = ctx.storage.get(_session_key(sender))
    # The service makes blocking HTTP calls (weather, LLM): keep the event loop free.
    reply = await asyncio.to_thread(service.handle_message, "\n".join(texts), session)
    ctx.storage.set(_session_key(sender), reply.session)
    await ctx.send(sender, build_message(reply))


@chat_proto.on_message(ChatAcknowledgement)
async def handle_ack(ctx: Context, sender: str, msg: ChatAcknowledgement) -> None:
    ctx.logger.debug(f"ack from {sender} for {msg.acknowledged_msg_id}")


agent.include(chat_proto, publish_manifest=True)


@agent.on_event("startup")
async def startup(ctx: Context) -> None:
    ctx.logger.info(f"Spoilcheck agent '{ctx.agent.name}' address: {ctx.agent.address}")
    ctx.logger.info(f"LLM: {'Nebius ' + settings.nebius_model if settings.llm_enabled else 'off (regex parser + templates)'}")


if __name__ == "__main__":
    agent.run()
