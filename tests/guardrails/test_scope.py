"""Tests for ScopeGuard — diff-size budget and repo allowlist."""
import pytest

from forge_core.guardrails import GuardViolation
from forge_core.guardrails.scope import ScopeGuard
from forge_core.schemas.pr import Patch


def _patch(file: str = "src/a.py", diff_lines: int = 10) -> Patch:
    diff = "\n".join([f"+line{i}" for i in range(diff_lines)])
    return Patch(file=file, diff=diff, confidence=0.90, is_safe_to_autocommit=True)


class TestScopeGuard:
    # ------------------------------------------------------------------
    # Diff size
    # ------------------------------------------------------------------

    def test_passes_within_budget(self) -> None:
        guard = ScopeGuard(max_diff_lines=100)
        assert guard.check(_patch(diff_lines=50)).passed

    def test_passes_at_exact_budget(self) -> None:
        guard = ScopeGuard(max_diff_lines=10)
        # 10 lines, exactly at limit
        assert guard.check(_patch(diff_lines=10)).passed

    def test_blocks_over_budget(self) -> None:
        guard = ScopeGuard(max_diff_lines=5)
        with pytest.raises(GuardViolation) as exc_info:
            guard.check(_patch(diff_lines=6))
        assert "ScopeGuard" in str(exc_info.value)
        assert "budget" in str(exc_info.value).lower() or "lines" in str(exc_info.value).lower()

    # ------------------------------------------------------------------
    # Blocked paths
    # ------------------------------------------------------------------

    @pytest.mark.parametrize(
        "blocked_file",
        [
            "auth/login.py",
            "payments/checkout.py",
            "migrations/0001.py",
            "secrets/vault.py",
            "keys/private.pem",
        ],
    )
    def test_blocks_default_blocked_paths(self, blocked_file: str) -> None:
        guard = ScopeGuard()
        with pytest.raises(GuardViolation):
            guard.check(_patch(file=blocked_file))

    def test_allows_normal_paths(self) -> None:
        guard = ScopeGuard()
        assert guard.check(_patch(file="src/utils.py")).passed

    def test_custom_blocked_paths(self) -> None:
        guard = ScopeGuard(blocked_paths=["internal/*"])
        with pytest.raises(GuardViolation):
            guard.check(_patch(file="internal/config.py"))

    def test_custom_blocked_paths_no_default_blocking(self) -> None:
        # With custom blocked paths, default 'auth/' is not blocked
        guard = ScopeGuard(blocked_paths=["dangerous/*"])
        result = guard.check(_patch(file="auth/login.py"))
        assert result.passed

    # ------------------------------------------------------------------
    # Repo allowlist
    # ------------------------------------------------------------------

    def test_allows_any_repo_when_no_allowlist(self) -> None:
        guard = ScopeGuard()
        result = guard.check_repo("https://github.com/any/repo")
        assert result.passed

    def test_allows_listed_repo(self) -> None:
        guard = ScopeGuard(allowed_repos=["https://github.com/org/myrepo"])
        result = guard.check_repo("https://github.com/org/myrepo")
        assert result.passed

    def test_blocks_unlisted_repo(self) -> None:
        guard = ScopeGuard(allowed_repos=["https://github.com/org/myrepo"])
        with pytest.raises(GuardViolation) as exc_info:
            guard.check_repo("https://github.com/other/repo")
        assert "allowlist" in str(exc_info.value).lower()

    def test_allowlist_is_case_insensitive(self) -> None:
        guard = ScopeGuard(allowed_repos=["https://github.com/Org/MyRepo"])
        result = guard.check_repo("https://github.com/org/myrepo")
        assert result.passed

    def test_allowlist_trailing_slash_ignored(self) -> None:
        guard = ScopeGuard(allowed_repos=["https://github.com/org/repo"])
        result = guard.check_repo("https://github.com/org/repo/")
        assert result.passed
