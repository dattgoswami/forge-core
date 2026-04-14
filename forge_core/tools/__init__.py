"""forge_core.tools — shared tool layer.

Import this package to access:
  - forge_tool   decorator for registering tools
  - ToolRegistry central tool registry
  - ForgeTool    tool metadata record

All tool modules (github, filesystem, execution, search) register their tools
automatically when imported. Adapters call ToolRegistry.by_risk() to convert
tools into their framework's native format.
"""
from forge_core.tools.registry import ForgeTool, ToolRegistry, forge_tool

# Eagerly import all tool modules so they register themselves.
# Do NOT import framework-specific adapters here.
import forge_core.tools.execution  # noqa: F401
import forge_core.tools.filesystem  # noqa: F401
import forge_core.tools.github  # noqa: F401
import forge_core.tools.search  # noqa: F401

__all__ = ["ForgeTool", "ToolRegistry", "forge_tool"]
