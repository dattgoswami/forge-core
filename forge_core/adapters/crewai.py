"""CrewAI adapter — wraps forge_core tools as CrewAI BaseTool instances."""
from __future__ import annotations

import asyncio
import inspect
from typing import Any

from forge_core.tools.registry import ForgeTool, ToolRegistry


def get_crewai_tools(
    risk_levels: tuple[str, ...] | list[str] = ("low", "medium"),
) -> list[Any]:
    """
    Convert forge_core tools into CrewAI-compatible BaseTool instances.

    Install requirement::

        pip install forge-core[crewai]

    Usage::

        from forge_core.adapters.crewai import get_crewai_tools

        tools = get_crewai_tools()
        agent = Agent(role="...", tools=tools, ...)
    """
    try:
        from crewai.tools import BaseTool as CrewBaseTool  # type: ignore[import]
        from pydantic import Field as PydanticField
    except ImportError as exc:
        raise ImportError(
            "CrewAI adapter requires crewai. "
            "Install with: pip install forge-core[crewai]"
        ) from exc

    result = []
    for entry in ToolRegistry.by_risk(risk_levels):
        result.append(_make_crewai_tool(entry, CrewBaseTool))
    return result


def _make_crewai_tool(entry: ForgeTool, CrewBaseTool: Any) -> Any:
    """Dynamically build a CrewAI BaseTool subclass wrapping a forge_core tool."""
    fn = entry.fn

    def _run(self: Any, **kwargs: Any) -> Any:
        if inspect.iscoroutinefunction(fn):
            try:
                loop = asyncio.get_running_loop()
                # If we're inside an event loop (e.g. CrewAI's async flow)
                import concurrent.futures

                with concurrent.futures.ThreadPoolExecutor() as pool:
                    future = pool.submit(asyncio.run, fn(**kwargs))
                    return future.result()
            except RuntimeError:
                return asyncio.run(fn(**kwargs))
        return fn(**kwargs)

    tool_cls = type(
        entry.name,
        (CrewBaseTool,),
        {
            "name": entry.name,
            "description": entry.description,
            "_run": _run,
        },
    )
    return tool_cls()
