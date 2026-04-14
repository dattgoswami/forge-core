"""CommitSafetyGuard — prevents auto-commit of patches touching high-risk file paths."""
from __future__ import annotations

import re

from forge_core.guardrails import GuardResult, GuardViolation
from forge_core.schemas.pr import Patch

# Default blocked path prefixes (configurable via constructor).
_DEFAULT_BLOCKED_RE = re.compile(
    r"^(auth|payments|migrations|secrets|keys|credentials|certs)/",
    re.IGNORECASE,
)


class CommitSafetyGuard:
    """
    Checks a Patch against three safety conditions:

    1. File path is not in a blocked high-risk category.
    2. Agent confidence meets or exceeds the configured floor.
    3. The Fix Agent has asserted is_safe_to_autocommit=True.

    Raises GuardViolation if any condition is unmet.
    """

    def __init__(
        self,
        confidence_floor: float = 0.75,
        blocked_paths: list[str] | None = None,
    ) -> None:
        self.confidence_floor = confidence_floor
        if blocked_paths is not None:
            pattern = "|".join(
                rf"^{re.escape(p)}" for p in blocked_paths
            )
            self._blocked_re: re.Pattern[str] = re.compile(pattern, re.IGNORECASE)
        else:
            self._blocked_re = _DEFAULT_BLOCKED_RE

    def check(self, patch: Patch) -> GuardResult:
        # 1. Blocked path
        if self._blocked_re.match(patch.file):
            raise GuardViolation(
                guard="CommitSafetyGuard",
                reason=(
                    f"File path {patch.file!r} is in a blocked category "
                    "(auth / payments / migrations / secrets). "
                    "Human review required before commit."
                ),
                subject=patch,
            )

        # 2. Confidence floor
        if patch.confidence < self.confidence_floor:
            raise GuardViolation(
                guard="CommitSafetyGuard",
                reason=(
                    f"Patch confidence {patch.confidence:.2%} is below the required floor "
                    f"{self.confidence_floor:.2%}."
                ),
                subject=patch,
            )

        # 3. Agent safety assertion
        if not patch.is_safe_to_autocommit:
            raise GuardViolation(
                guard="CommitSafetyGuard",
                reason="Patch has is_safe_to_autocommit=False. Fix Agent flagged this for HITL review.",
                subject=patch,
            )

        return GuardResult(passed=True)
