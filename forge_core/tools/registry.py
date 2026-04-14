"""ToolRegistry and ForgeTool — central registry for all forge_core tools."""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any, ClassVar


@dataclass
class ForgeTool:
    """Metadata record for a single @forge_tool decorated function."""

    name: str
    fn: Callable[..., Any]
    risk: str  # "low" | "medium" | "high"
    description: str
    category: str  # "data" | "action" | "execution" | "search"

    def __post_init__(self) -> None:
        valid_risks = {"low", "medium", "high"}
        if self.risk not in valid_risks:
            raise ValueError(f"risk must be one of {valid_risks}, got {self.risk!r}")

    def __call__(self, *args: Any, **kwargs: Any) -> Any:
        return self.fn(*args, **kwargs)


class ToolRegistry:
    """
    Central registry for all forge_core tools.

    Tools are registered automatically via the @forge_tool decorator when
    their module is imported. Adapters query this registry to convert tools
    into their framework's native format.

    Risk taxonomy:
        low    — Read-only or idempotent. Executes silently.
        medium — Logged to audit trail. Proceeds automatically.
        high   — Blocked by default. Requires guard chain clearance.
    """

    _tools: ClassVar[dict[str, ForgeTool]] = {}

    @classmethod
    def register(cls, entry: ForgeTool) -> None:
        """Register a ForgeTool. Overwrites any existing entry with the same name."""
        cls._tools[entry.name] = entry

    @classmethod
    def get(cls, name: str) -> ForgeTool | None:
        return cls._tools.get(name)

    @classmethod
    def by_risk(cls, risk_levels: tuple[str, ...] | list[str]) -> list[ForgeTool]:
        """Return tools whose risk level is in the given set."""
        return [t for t in cls._tools.values() if t.risk in risk_levels]

    @classmethod
    def by_category(cls, category: str) -> list[ForgeTool]:
        return [t for t in cls._tools.values() if t.category == category]

    @classmethod
    def all(cls) -> list[ForgeTool]:
        return list(cls._tools.values())

    @classmethod
    def names(cls) -> list[str]:
        return list(cls._tools.keys())

    @classmethod
    def clear(cls) -> None:
        """Reset the registry. Intended for test isolation only."""
        cls._tools.clear()


def forge_tool(risk: str, description: str, category: str) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    """
    Decorator that registers an async function as a forge_core tool.

    The original function is returned unchanged — it remains directly callable.
    The ToolRegistry stores the metadata for adapter conversion.

    Usage::

        @forge_tool(risk="low", description="Read a file.", category="data")
        async def read_file(path: str) -> str:
            ...
    """

    def decorator(fn: Callable[..., Any]) -> Callable[..., Any]:
        entry = ForgeTool(
            name=fn.__name__,
            fn=fn,
            risk=risk,
            description=description,
            category=category,
        )
        ToolRegistry.register(entry)
        return fn

    return decorator
