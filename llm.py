"""Thin Ollama wrapper that records token usage on the current Langfuse span."""

from __future__ import annotations

from typing import Any

import ollama
from langfuse import get_client

from prompts import Prompt
from dotenv import load_dotenv

load_dotenv()
_langfuse = get_client()


def chat(
    prompt: Prompt,
    messages: list[dict[str, Any]],
    tools: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Call ``ollama.chat`` and record usage on the current generation span.

    The caller is expected to wrap this in an ``@observe(as_type="generation")``
    function so token usage attaches to the right span.
    """
    response = ollama.chat(
        model=prompt.model,
        messages=messages,
        tools=tools,
    )

    input_tokens = response.get("prompt_eval_count", 0)
    output_tokens = response.get("eval_count", 0)

    _langfuse.update_current_generation(
        model=prompt.model,
        prompt=prompt.ref,
        usage_details={
            "input": input_tokens,
            "output": output_tokens,
            "total": input_tokens + output_tokens,
        },
    )

    return response
