"""forge_core.adapters — optional framework-specific wiring.

Each adapter module converts forge_core tools into the target framework's
native tool format.  Adapter modules use lazy imports so that framework
packages are only required when the adapter is actually used.

Available adapters (install the corresponding extra):
    openai_sdk  — pip install forge-core[openai]
    langgraph   — pip install forge-core[langgraph]
    crewai      — pip install forge-core[crewai]
    adk         — pip install forge-core[adk]
    strands     — pip install forge-core[strands]
"""
from forge_core.adapters.base import ForgeAdapter, ForgeRunResult

__all__ = ["ForgeAdapter", "ForgeRunResult"]
