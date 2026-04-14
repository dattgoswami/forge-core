"""Tests for CommitSafetyGuard — path, confidence, and flag checks."""
import pytest

from forge_core.guardrails import GuardChain, GuardViolation
from forge_core.guardrails.commit_safety import CommitSafetyGuard
from forge_core.schemas.pr import Patch


def _patch(
    file: str = "src/utils.py",
    confidence: float = 0.90,
    safe: bool = True,
) -> Patch:
    return Patch(file=file, diff="@@ -1 +1 @@\n-old\n+new", confidence=confidence, is_safe_to_autocommit=safe)


class TestCommitSafetyGuard:
    def test_passes_clean_patch(self, safe_patch: Patch) -> None:
        guard = CommitSafetyGuard()
        result = guard.check(safe_patch)
        assert result.passed

    # ------------------------------------------------------------------
    # Blocked paths
    # ------------------------------------------------------------------

    @pytest.mark.parametrize(
        "blocked_file",
        [
            "auth/login.py",
            "auth/oauth.py",
            "payments/stripe.py",
            "migrations/0001_initial.py",
            "secrets/api_keys.txt",
        ],
    )
    def test_blocks_high_risk_paths(self, blocked_file: str) -> None:
        guard = CommitSafetyGuard()
        with pytest.raises(GuardViolation) as exc_info:
            guard.check(_patch(file=blocked_file))
        assert "CommitSafetyGuard" in str(exc_info.value)
        assert blocked_file in str(exc_info.value)

    def test_allows_non_blocked_path(self) -> None:
        guard = CommitSafetyGuard()
        result = guard.check(_patch(file="src/helpers.py"))
        assert result.passed

    def test_custom_blocked_paths(self) -> None:
        guard = CommitSafetyGuard(blocked_paths=["dangerous/"])
        with pytest.raises(GuardViolation):
            guard.check(_patch(file="dangerous/thing.py"))

    def test_custom_blocked_paths_safe_default(self) -> None:
        # Custom paths don't include 'auth/' — should pass
        guard = CommitSafetyGuard(blocked_paths=["dangerous/"])
        result = guard.check(_patch(file="auth/login.py"))
        assert result.passed

    # ------------------------------------------------------------------
    # Confidence floor
    # ------------------------------------------------------------------

    def test_blocks_below_confidence_floor(self) -> None:
        guard = CommitSafetyGuard(confidence_floor=0.80)
        with pytest.raises(GuardViolation) as exc_info:
            guard.check(_patch(confidence=0.79))
        assert "0.79" in str(exc_info.value) or "79" in str(exc_info.value)

    def test_passes_at_exact_confidence_floor(self) -> None:
        guard = CommitSafetyGuard(confidence_floor=0.75)
        result = guard.check(_patch(confidence=0.75))
        assert result.passed

    def test_passes_above_confidence_floor(self) -> None:
        guard = CommitSafetyGuard(confidence_floor=0.75)
        result = guard.check(_patch(confidence=1.0))
        assert result.passed

    # ------------------------------------------------------------------
    # is_safe_to_autocommit flag
    # ------------------------------------------------------------------

    def test_blocks_unsafe_flag(self, unsafe_flag_patch: Patch) -> None:
        guard = CommitSafetyGuard()
        with pytest.raises(GuardViolation) as exc_info:
            guard.check(unsafe_flag_patch)
        assert "is_safe_to_autocommit=False" in str(exc_info.value)

    # ------------------------------------------------------------------
    # Violation carries subject
    # ------------------------------------------------------------------

    def test_violation_carries_patch_subject(self, blocked_path_patch: Patch) -> None:
        guard = CommitSafetyGuard()
        with pytest.raises(GuardViolation) as exc_info:
            guard.check(blocked_path_patch)
        assert exc_info.value.subject is blocked_path_patch

    # ------------------------------------------------------------------
    # GuardChain integration
    # ------------------------------------------------------------------

    def test_guard_chain_passes_clean(self, safe_patch: Patch) -> None:
        chain = GuardChain(CommitSafetyGuard())
        result = chain.check(safe_patch)
        assert result.passed

    def test_guard_chain_stops_at_first_violation(self, blocked_path_patch: Patch) -> None:
        chain = GuardChain(CommitSafetyGuard(), CommitSafetyGuard())
        with pytest.raises(GuardViolation):
            chain.check(blocked_path_patch)
