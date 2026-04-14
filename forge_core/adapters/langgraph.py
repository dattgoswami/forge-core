"""LangGraph adapter — wraps forge_core tools as LangChain @tool objects."""
from __future__ import annotations

from typing import Any

from forge_core.tools.registry import ForgeTool, ToolRegistry


def get_langgraph_tools(
    risk_levels: tuple[str, ...] | list[str] = ("low", "medium"),
) -> list[Any]:
    """
    Convert forge_core tools into LangChain-compatible @tool decorated callables.

    The returned list can be passed directly to a LangGraph agent node or to
    `ChatAnthropic.bind_tools()`.

    Install requirement::

        pip install forge-core[langgraph]

    Usage::

        from forge_core.adapters.langgraph import get_langgraph_tools

        tools = get_langgraph_tools(risk_levels=("low", "medium"))
        llm_with_tools = model.bind_tools(tools)
    """
    try:
        from langchain_core.tools import tool as lc_tool  # type: ignore[import]
    except ImportError as exc:
        raise ImportError(
            "LangGraph adapter requires langchain-core. "
            "Install with: pip install forge-core[langgraph]"
        ) from exc

    result = []
    for entry in ToolRegistry.by_risk(risk_levels):
        # lc_tool wraps an async function and reads its docstring + type hints.
        wrapped = lc_tool(entry.fn, name=entry.name, description=entry.description)
        result.append(wrapped)
    return result
