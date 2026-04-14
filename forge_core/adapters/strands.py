"""AWS Strands adapter — wraps forge_core tools using the @tool decorator."""
from __future__ import annotations

from typing import Any

from forge_core.tools.registry import ForgeTool, ToolRegistry


def get_strands_tools(
    risk_levels: tuple[str, ...] | list[str] = ("low", "medium"),
) -> list[Any]:
    """
    Convert forge_core tools into AWS Strands @tool decorated functions.

    Install requirement::

        pip install forge-core[strands]

    Usage::

        from forge_core.adapters.strands import get_strands_tools

        tools = get_strands_tools()
        agent = Agent(tools=tools, ...)
    """
    try:
        from strands import tool as strands_tool  # type: ignore[import]
    except ImportError as exc:
        raise ImportError(
            "Strands adapter requires strands-agents. "
            "Install with: pip install forge-core[strands]"
        ) from exc

    result = []
    for entry in ToolRegistry.by_risk(risk_levels):
        # Strands @tool reads the function's docstring and type hints for schema.
        decorated = strands_tool(entry.fn)
        result.append(decorated)
    return result
