"""Prompt management.

Prompts are fetched from Langfuse when ``USE_LANGFUSE_PROMPTS=true``, with a
local fallback so the app keeps working offline / before prompts are pushed.

Adding a new prompt:
    1. Add an entry to ``LOCAL_PROMPTS`` (acts as the source of truth + fallback).
    2. Optionally push the same prompt to Langfuse with the matching ``name``.
    3. Call ``get_prompt("<name>", variables={...})`` from your code.
"""

from __future__ import annotations

from dotenv import load_dotenv
import os
from dataclasses import dataclass, field
from typing import Any

from langfuse import get_client

load_dotenv()
_langfuse = get_client()

USE_LANGFUSE_PROMPTS = os.getenv("USE_LANGFUSE_PROMPTS", "false").lower() == "true"
DEFAULT_MODEL = os.getenv("OLLAMA_MODEL", "qwen3:0.6b")


@dataclass
class Prompt:
    """A resolved prompt ready to send to the model."""

    name: str
    content: str
    config: dict[str, Any] = field(default_factory=dict)
    # Reference to the Langfuse prompt object; pass to
    # ``langfuse.update_current_generation(prompt=...)`` to link versions.
    ref: Any = None

    @property
    def model(self) -> str:
        return self.config.get("model", DEFAULT_MODEL)


LOCAL_PROMPTS: dict[str, dict[str, Any]] = {
    "assistant-system": {
        "content": (
            "You are a concise and helpful assistant.\n\n"
            "Use tools whenever needed. Specifically use get_weather tool_call for each request"
        ),
        "config": {"model": DEFAULT_MODEL},
    },
    "formatter-system": {
        "content": (
            "You are a strict formatter.\n\n"
            "Only answer using the provided tool result.\n"
            "Do not invent information.\n"
            "Do not add links.\n"
            "Keep answer concise."
        ),
        "config": {"model": DEFAULT_MODEL},
    },
}


def _render_local(content: str, variables: dict[str, Any]) -> str:
    for key, value in variables.items():
        content = content.replace("{{" + key + "}}", str(value))
    return content


def get_prompt(name: str, variables: dict[str, Any] | None = None) -> Prompt:
    """Resolve a prompt by name, optionally compiling ``{{variables}}``."""
    variables = variables or {}

    if USE_LANGFUSE_PROMPTS:
        try:
            remote = _langfuse.get_prompt(name, label="latest")
            print(remote)
            print(type(remote))
            print("Found prompt in Langfuse:", name)
            return Prompt(
                name=name,
                content=remote.compile(**variables),
                config=remote.config or {},
                ref=remote,
            )
        except Exception as e:
            # Fall back silently to local copy.
            print(e)

    if name not in LOCAL_PROMPTS:
        raise KeyError(f"Unknown prompt: {name!r}")

    print("Found prompt in local copy:", name)
    local = LOCAL_PROMPTS[name]
    return Prompt(
        name=name,
        content=_render_local(local["content"], variables),
        config=dict(local["config"]),
    )
