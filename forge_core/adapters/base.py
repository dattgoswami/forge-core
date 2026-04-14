"""ForgeAdapter ABC — the contract every framework adapter must satisfy."""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field

from forge_core.schemas.plan import ImplementationPlan
from forge_core.schemas.pr import PRDraft
from forge_core.schemas.verification import VerificationReport


@dataclass
class ForgeRunResult:
    """Outcome of a full issue → PR pipeline run."""

    issue_url: str
    plan: ImplementationPlan | None = None
    verification: VerificationReport | None = None
    pr_draft: PRDraft | None = None
    succeeded: bool = False
    error: str | None = None
    duration_seconds: float = 0.0
    tokens_used: int = 0
    cost_usd: float = 0.0
    guardrail_trips: int = 0
    hitl_rejections: int = 0
    repair_attempts: int = 0


class ForgeAdapter(ABC):
    """
    Base class that every framework adapter implements.

    Adapters are thin (≤ 300 LOC) orchestration wiring layers that:
    - Consume forge_core tools via ToolRegistry
    - Produce and consume forge_core schemas
    - Delegate guardrail logic to forge_core.guardrails
    - Delegate sandbox management to forge_core.sandbox

    Adapters do NOT re-implement any tool, guardrail, or sandbox logic.

    To plug into the eval harness, implement all three abstract methods.
    """

    @abstractmethod
    async def run(self, issue_url: str, repo_path: str) -> ForgeRunResult:
        """
        Execute the full issue → PR pipeline.
        Returns a ForgeRunResult regardless of success or failure.
        """
        ...

    @abstractmethod
    async def get_plan(self, issue_url: str, repo_path: str) -> ImplementationPlan:
        """
        Run only the planning stage and return the ImplementationPlan.
        Used for plan-approval HITL flows and plan-level evals.
        """
        ...

    @abstractmethod
    async def verify(self, repo_path: str, branch: str) -> VerificationReport:
        """
        Run only verification (tests + linting) on the given branch.
        Used for standalone verification runs and post-repair evals.
        """
        ...
