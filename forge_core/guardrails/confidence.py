"""ConfidenceGuard — standalone confidence-floor enforcement for Patch objects."""
from __future__ import annotations

from forge_core.guardrails import GuardResult, GuardViolation
from forge_core.schemas.pr import Patch


class ConfidenceGuard:
    """
    Standalone guard that checks a Patch's confidence score against a floor.

    Use this when you want confidence enforcement without the full
    CommitSafetyGuard (path checks + flag checks).  The two guards compose
    cleanly inside a GuardChain.
    """

    def __init__(self, floor: float = 0.75) -> None:
        if not 0.0 <= floor <= 1.0:
            raise ValueError(f"floor must be in [0.0, 1.0], got {floor}")
        self.floor = floor

    def check(self, patch: Patch) -> GuardResult:
        if patch.confidence < self.floor:
            raise GuardViolation(
                guard="ConfidenceGuard",
                reason=(
                    f"Patch confidence {patch.confidence:.2%} is below the required floor "
                    f"{self.floor:.2%} for file {patch.file!r}."
                ),
                subject=patch,
            )
        return GuardResult(passed=True)
