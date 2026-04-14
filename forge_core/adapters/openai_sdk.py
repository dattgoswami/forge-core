"""OpenAI Agents SDK adapter — converts forge_core tools to OpenAI function schemas."""
from __future__ import annotations

import inspect
import types
import typing
from typing import Any

from forge_core.tools.registry import ForgeTool, ToolRegistry


def get_openai_tools(
    risk_levels: tuple[str, ...] | list[str] = ("low", "medium"),
) -> list[dict[str, Any]]:
    """
    Convert forge_core tools into OpenAI-format tool schema dicts.

    Each returned dict has the shape::

        {
            "type": "function",
            "function": {
                "name": "...",
                "description": "...",
                "parameters": {...}   # JSON Schema
            }
        }

    Pass the returned list to the OpenAI Agents SDK Agent(tools=...) argument.

    Install requirement::

        pip install forge-core[openai]

    Note: This function does NOT import the OpenAI SDK itself — it only
    builds the schema dicts.  Import openai in your adapter, not here.
    """
    forge_tools = ToolRegistry.by_risk(risk_levels)
    return [_build_openai_schema(t) for t in forge_tools]


def get_openai_tool_functions(
    risk_levels: tuple[str, ...] | list[str] = ("low", "medium"),
) -> list[Any]:
    """
    Return the raw callables for the forge_core tools at the given risk levels.
    Use together with get_openai_tools() to build an OpenAI FunctionTool list.
    """
    return [t.fn for t in ToolRegistry.by_risk(risk_levels)]


def _build_openai_schema(entry: ForgeTool) -> dict[str, Any]:
    fn = entry.fn
    sig = inspect.signature(fn)

    try:
        hints = typing.get_type_hints(fn)
    except Exception:
        hints = {}

    properties: dict[str, Any] = {}
    required: list[str] = []

    for param_name, param in sig.parameters.items():
        if param_name in ("self", "cls"):
            continue
        type_hint = hints.get(param_name)
        properties[param_name] = _hint_to_json_schema(type_hint)
        if param.default is inspect.Parameter.empty:
            required.append(param_name)

    return {
        "type": "function",
        "function": {
            "name": entry.name,
            "description": entry.description,
            "parameters": {
                "type": "object",
                "properties": properties,
                "required": required,
            },
        },
    }


def _hint_to_json_schema(hint: Any) -> dict[str, Any]:
    """Convert a Python type hint to a JSON Schema dict (best-effort)."""
    if hint is None or hint is inspect.Parameter.empty:
        return {"type": "string"}
    if hint is str:
        return {"type": "string"}
    if hint is int:
        return {"type": "integer"}
    if hint is float:
        return {"type": "number"}
    if hint is bool:
        return {"type": "boolean"}

    origin = getattr(hint, "__origin__", None)
    args = getattr(hint, "__args__", ())

    if origin is list or origin is typing.List:
        item_schema = _hint_to_json_schema(args[0]) if args else {"type": "string"}
        return {"type": "array", "items": item_schema}

    # Handle Optional[X] = Union[X, None]
    if origin is typing.Union or origin is types.UnionType:
        non_none = [a for a in args if a is not type(None)]
        if len(non_none) == 1:
            schema = _hint_to_json_schema(non_none[0])
            return {**schema, "nullable": True}

    return {"type": "string"}
