"""Google ADK adapter — wraps forge_core tools as ADK FunctionTool definitions."""
from __future__ import annotations

from typing import Any

from forge_core.tools.registry import ForgeTool, ToolRegistry


def get_adk_tools(
    risk_levels: tuple[str, ...] | list[str] = ("low", "medium"),
) -> list[Any]:
    """
    Convert forge_core tools into Google ADK FunctionTool objects.

    Install requirement::

        pip install forge-core[adk]

    Usage::

        from forge_core.adapters.adk import get_adk_tools

        tools = get_adk_tools()
        agent = LlmAgent(tools=tools, ...)
    """
    try:
        from google.adk.tools import FunctionTool  # type: ignore[import]
    except ImportError as exc:
        raise ImportError(
            "ADK adapter requires google-adk. "
            "Install with: pip install forge-core[adk]"
        ) from exc

    result = []
    for entry in ToolRegistry.by_risk(risk_levels):
        result.append(FunctionTool(entry.fn))
    return result
