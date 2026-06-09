"""Tool implementations and schemas exposed to the model."""

from __future__ import annotations

from typing import Any, Callable

from langfuse import observe


def get_weather(city: str) -> str:
    weather_data = {
        "bangalore": "22°C, cloudy",
        "mumbai": "30°C, humid",
        "delhi": "35°C, hot",
    }
    return weather_data.get(city.lower(), "Weather not found")


@observe(name="weather-tool")
def _traced_get_weather(city: str) -> str:
    return get_weather(city)


# name -> (callable, ollama tool schema)
TOOLS: dict[str, tuple[Callable[..., Any], dict[str, Any]]] = {
    "get_weather": (
        _traced_get_weather,
        {
            "type": "function",
            "function": {
                "name": "get_weather",
                "description": "Get weather for a city",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "city": {"type": "string", "description": "City name"}
                    },
                    "required": ["city"],
                },
            },
        },
    ),
}


def tool_schemas() -> list[dict[str, Any]]:
    return [schema for _, schema in TOOLS.values()]


def call_tool(name: str, arguments: dict[str, Any]) -> Any:
    if name not in TOOLS:
        raise ValueError(f"Unknown tool: {name!r}")
    func, _ = TOOLS[name]
    return func(**arguments)
