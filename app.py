"""Interactive Ollama chat with Langfuse tracing + prompt management."""

from __future__ import annotations

import os

from dotenv import load_dotenv
from langfuse import get_client, observe, propagate_attributes

from llm import chat as llm_chat
from prompts import get_prompt
from tools import call_tool, tool_schemas

load_dotenv()

langfuse = get_client()
SESSION_ID = os.getenv("LANGFUSE_SESSION_ID", "abhishek-local-session")
USER_ID = os.getenv("LANGFUSE_USER_ID", "user_123")


def _initial_messages() -> list[dict]:
    system_prompt = get_prompt("assistant-system")
    content = system_prompt.content
    if isinstance(content, list):
        content = "\n".join(str(x) for x in content)
    return [{"role": "system", "content": content}]


messages: list[dict] = _initial_messages()


@observe(name="formatter-llm-call", as_type="generation")
def format_tool_result(tool_result: str) -> str:
    prompt = get_prompt("formatter-system")
    response = llm_chat(
        prompt,
        messages=[
            {"role": "system", "content": prompt.content},
            {"role": "user", "content": f"Tool result: {tool_result}"},
        ],
    )
    return response["message"]["content"]


@observe(name="find-tool", as_type="generation")
def find_tool(history: list[dict]) -> dict:
    prompt = get_prompt("assistant-system")
    return llm_chat(prompt, messages=history, tools=tool_schemas())


@observe()
def chat(user_input: str) -> None:
    messages.append({"role": "user", "content": user_input})

    response = find_tool(messages)
    message = response["message"]

    print("\nMODEL RESPONSE:\n")
    print(message)

    if message.get("tool_calls"):
        tool_call = message["tool_calls"][0]
        function_name = tool_call["function"]["name"]
        arguments = tool_call["function"]["arguments"]

        print("\nTOOL INVOKED:\n")
        print(function_name)
        print(arguments)

        tool_result = call_tool(function_name, arguments)

        print("\nTOOL RESULT:\n")
        print(tool_result)

        assistant_message = format_tool_result(tool_result)
    else:
        assistant_message = message["content"]

    print("\nASSISTANT:\n")
    print(assistant_message)

    messages.append({"role": "assistant", "content": assistant_message})

    langfuse.update_current_span(
        input=messages,
        output=assistant_message,
        metadata={
            "find_tool_input_tokens": response.get("prompt_eval_count", 0),
            "find_tool_output_tokens": response.get("eval_count", 0),
        },
    )


def main() -> None:
    try:
        while True:
            user_input = input("\nYou: ")
            if user_input.lower() in {"exit", "quit"}:
                break
            with propagate_attributes(session_id=SESSION_ID, user_id=USER_ID):
                chat(user_input)
    finally:
        langfuse.flush()


if __name__ == "__main__":
    main()
