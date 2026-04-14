"""
forge-core: Shared domain library for agentic software engineering systems.

What this provides (below orchestration):
- forge_core.schemas   — Pydantic inter-agent contracts
- forge_core.tools     — @forge_tool decorated functions + ToolRegistry
- forge_core.guardrails — pure-Python safety logic
- forge_core.sandbox   — DockerSandbox isolated execution
- forge_core.evals     — ForgeEvaluator harness + metrics
- forge_core.adapters  — thin framework wiring (optional extras)

What this does NOT provide:
- Orchestration, state machines, or control flow
- Constraints on how adapters use their frameworks
- Dependencies on LangGraph, OpenAI SDK, CrewAI, ADK, or Strands in core

Quick start::

    from forge_core.tools import ToolRegistry
    from forge_core.guardrails import CommitSafetyGuard, GuardChain
    from forge_core.schemas import ImplementationPlan, Patch
    from forge_core.sandbox import DockerSandbox

    # All tools registered via @forge_tool are available here:
    tools = ToolRegistry.by_risk(("low", "medium"))

    # Compose safety logic:
    guard = GuardChain(CommitSafetyGuard(confidence_floor=0.80))
    guard.check(patch)   # raises GuardViolation or returns GuardResult(passed=True)

    # Run sandboxed:
    async with DockerSandbox(repo_path="/tmp/myrepo") as sb:
        result = await sb.run_tests()
"""
__version__ = "1.0.0"
__all__ = ["__version__"]
