from __future__ import annotations
import os
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from dotenv import load_dotenv
from langfuse import get_client, observe, propagate_attributes

from llm import chat as llm_chat
from prompts import get_prompt
from tools import call_tool, tool_schemas

load_dotenv()

app = FastAPI()
langfuse = get_client()

# In-memory storage for session history
# Note: For production, use a database (Redis/Postgres) to persist messages
sessions = {}

class ChatRequest(BaseModel):
    user_id: str
    session_id: str
    message: str

def _initial_messages() -> list[dict]:
    system_prompt = get_prompt("assistant-system")
    content = system_prompt.content
    if isinstance(content, list):
        content = "\n".join(str(x) for x in content)
    return [{"role": "system", "content": content}]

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

@app.post("/chat")
async def chat_endpoint(request: ChatRequest):
    # Initialize session history if new
    if request.session_id not in sessions:
        sessions[request.session_id] = _initial_messages()
    
    messages = sessions[request.session_id]
    messages.append({"role": "user", "content": request.message})

    with propagate_attributes(session_id=request.session_id, user_id=request.user_id):
        response = find_tool(messages)
        message = response["message"]

        if message.get("tool_calls"):
            tool_call = message["tool_calls"][0]
            function_name = tool_call["function"]["name"]
            arguments = tool_call["function"]["arguments"]
            tool_result = call_tool(function_name, arguments)
            assistant_message = format_tool_result(tool_result)
        else:
            assistant_message = message["content"]

        messages.append({"role": "assistant", "content": assistant_message})

        langfuse.update_current_span(
            input=messages,
            output=assistant_message,
            metadata={
                "find_tool_input_tokens": response.get("prompt_eval_count", 0),
                "find_tool_output_tokens": response.get("eval_count", 0),
            },
        )

    return {"response": assistant_message}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=2000)