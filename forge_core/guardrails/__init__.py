"""forge_core.guardrails — pure-Python safety logic with no framework assumptions.

Every guard exposes a synchronous `.check(subject)` method that either returns
`GuardResult(passed=True)` or raises `GuardViolation`. Framework adapters wire
guards into their native hook points; the logic never duplicates.

GuardChain composes multiple guards of the same subject type. The first violation
halts the chain.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class GuardResult:
    passed: bool
    message: str = ""


@dataclass
class GuardViolation(Exception):
    """Raised by a guard when a safety check fails."""

    guard: str
    reason: str
    subject: Any = field(default=None, repr=False)

    def __str__(self) -> str:
        return f"[{self.guard}] {self.reason}"


class GuardChain:
    """
    Run multiple guards in sequence against the same subject.
    The first GuardViolation halts the chain and propagates to the caller.

    Example::

        chain = GuardChain(
            CommitSafetyGuard(confidence_floor=0.80),
            ScopeGuard(max_diff_lines=5000),
        )
        chain.check(patch)   # raises GuardViolation or returns GuardResult(passed=True)
    """

    def __init__(self, *guards: Any) -> None:
        self.guards = list(guards)

    def check(self, subject: Any) -> GuardResult:
        for guard in self.guards:
            guard.check(subject)  # propagates GuardViolation on failure
        return GuardResult(passed=True)

    def add(self, guard: Any) -> "GuardChain":
        """Return a new GuardChain with the additional guard appended."""
        return GuardChain(*self.guards, guard)


from forge_core.guardrails.commit_safety import CommitSafetyGuard  # noqa: E402
from forge_core.guardrails.confidence import ConfidenceGuard  # noqa: E402
from forge_core.guardrails.injection import PromptInjectionGuard  # noqa: E402
from forge_core.guardrails.pii import PIIGuard  # noqa: E402
from forge_core.guardrails.scope import ScopeGuard  # noqa: E402

__all__ = [
    "GuardResult",
    "GuardViolation",
    "GuardChain",
    "CommitSafetyGuard",
    "ConfidenceGuard",
    "PromptInjectionGuard",
    "PIIGuard",
    "ScopeGuard",
]
