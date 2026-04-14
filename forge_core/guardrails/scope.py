"""ScopeGuard — repo allowlist enforcement and diff-size budget guard."""
from __future__ import annotations

import fnmatch
import re

from forge_core.guardrails import GuardResult, GuardViolation
from forge_core.schemas.pr import Patch


class ScopeGuard:
    """
    Enforces two scope constraints on a Patch:

    1. Diff size: The patch must not exceed `max_diff_lines` added/removed lines.
    2. Blocked path patterns: The patched file must not match any blocked glob.

    Repo-level allowlisting (which repos the agent may touch) is checked separately
    via `check_repo(repo_url)` since tools receive the repo URL, not a Patch.
    """

    def __init__(
        self,
        max_diff_lines: int = 10_000,
        blocked_paths: list[str] | None = None,
        allowed_repos: list[str] | None = None,
    ) -> None:
        self.max_diff_lines = max_diff_lines
        self._blocked_paths: list[str] = blocked_paths or [
            "auth/*",
            "payments/*",
            "migrations/*",
            "secrets/*",
            "keys/*",
            "credentials/*",
        ]
        self._allowed_repos: list[str] = allowed_repos or []

    def check(self, patch: Patch) -> GuardResult:
        # 1. Diff size
        diff_lines = len(patch.diff.splitlines())
        if diff_lines > self.max_diff_lines:
            raise GuardViolation(
                guard="ScopeGuard",
                reason=(
                    f"Patch for {patch.file!r} contains {diff_lines} diff lines, "
                    f"exceeding the budget of {self.max_diff_lines}."
                ),
                subject=patch,
            )

        # 2. Blocked paths (glob matching)
        for glob in self._blocked_paths:
            if fnmatch.fnmatch(patch.file, glob):
                raise GuardViolation(
                    guard="ScopeGuard",
                    reason=(
                        f"File {patch.file!r} matches blocked path pattern {glob!r}. "
                        "This path requires explicit human approval."
                    ),
                    subject=patch,
                )

        return GuardResult(passed=True)

    def check_repo(self, repo_url: str) -> GuardResult:
        """Verify that the repo URL is in the configured allowlist."""
        if not self._allowed_repos:
            # No allowlist configured — allow all repos.
            return GuardResult(passed=True)

        normalized = repo_url.rstrip("/").lower()
        for allowed in self._allowed_repos:
            if normalized == allowed.rstrip("/").lower():
                return GuardResult(passed=True)

        raise GuardViolation(
            guard="ScopeGuard",
            reason=(
                f"Repository {repo_url!r} is not in the configured allowlist. "
                f"Allowed: {self._allowed_repos!r}"
            ),
            subject=repo_url,
        )
