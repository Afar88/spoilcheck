"""Settings read from environment variables only (never hard-coded keys)."""

from __future__ import annotations

import os
from dataclasses import dataclass

#: Nebius Token Factory OpenAI-compatible endpoint, from
#: https://docs.tokenfactory.nebius.com/api-reference/introduction
DEFAULT_NEBIUS_BASE_URL = "https://api.tokenfactory.nebius.com/v1/"
#: Open-weights model listed in the Nebius model catalog
#: (https://tokenfactory.nebius.com/models/catalog) and used in Nebius docs
#: (https://docs.tokenfactory.nebius.com/integrations/api/litellm).
DEFAULT_NEBIUS_MODEL = "meta-llama/Llama-3.3-70B-Instruct"


def _flag(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class Settings:
    nebius_api_key: str | None
    nebius_base_url: str
    nebius_model: str
    default_timezone: str
    cards_enabled: bool
    use_llm_phrasing: bool
    agent_name: str
    agent_seed: str | None
    agent_port: int

    @property
    def llm_enabled(self) -> bool:
        return bool(self.nebius_api_key)


def load_settings() -> Settings:
    try:  # optional: read a local .env during development
        from dotenv import load_dotenv

        load_dotenv()
    except ImportError:
        pass
    return Settings(
        nebius_api_key=os.getenv("NEBIUS_API_KEY") or None,
        nebius_base_url=os.getenv("NEBIUS_BASE_URL", DEFAULT_NEBIUS_BASE_URL),
        nebius_model=os.getenv("NEBIUS_MODEL", DEFAULT_NEBIUS_MODEL),
        default_timezone=os.getenv("SPOILCHECK_DEFAULT_TZ", "Africa/Lagos"),
        cards_enabled=_flag("SPOILCHECK_CARDS", True),
        use_llm_phrasing=_flag("SPOILCHECK_LLM_PHRASING", True),
        agent_name=os.getenv("AGENT_NAME", "spoilcheck"),
        agent_seed=os.getenv("AGENT_SEED") or None,
        agent_port=int(os.getenv("AGENT_PORT", "8000")),
    )
