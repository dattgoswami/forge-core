"""Tests for ConfidenceGuard and GuardChain composition."""
import pytest

from forge_core.guardrails import GuardChain, GuardResult, GuardViolation
from forge_core.guardrails.confidence import ConfidenceGuard
from forge_core.guardrails.commit_safety import CommitSafetyGuard
from forge_core.guardrails.scope import ScopeGuard
from forge_core.schemas.pr import Patch


def _patch(confidence: float = 0.90, file: str = "src/a.py") -> Patch:
    return Patch(
        file=file,
        diff="+line",
        confidence=confidence,
        is_safe_to_autocommit=True,
    )


class TestConfidenceGuard:
    def test_passes_at_floor(self) -> None:
        guard = ConfidenceGuard(floor=0.75)
        assert guard.check(_patch(0.75)).passed

    def test_passes_above_floor(self) -> None:
        guard = ConfidenceGuard(floor=0.75)
        assert guard.check(_patch(1.0)).passed

    def test_blocks_below_floor(self) -> None:
        guard = ConfidenceGuard(floor=0.75)
        with pytest.raises(GuardViolation) as exc_info:
            guard.check(_patch(0.74))
        assert "ConfidenceGuard" in str(exc_info.value)
        assert "0.74" in str(exc_info.value) or "74" in str(exc_info.value)

    def test_invalid_floor_raises(self) -> None:
        with pytest.raises(ValueError):
            ConfidenceGuard(floor=1.5)

    def test_invalid_floor_negative(self) -> None:
        with pytest.raises(ValueError):
            ConfidenceGuard(floor=-0.1)

    def test_floor_zero_always_passes(self) -> None:
        guard = ConfidenceGuard(floor=0.0)
        assert guard.check(_patch(0.0)).passed

    def test_floor_one_blocks_below_one(self) -> None:
        guard = ConfidenceGuard(floor=1.0)
        with pytest.raises(GuardViolation):
            guard.check(_patch(0.999))

    def test_violation_carries_file_info(self) -> None:
        guard = ConfidenceGuard(floor=0.9)
        with pytest.raises(GuardViolation) as exc_info:
            guard.check(_patch(0.5, file="src/main.py"))
        assert "src/main.py" in str(exc_info.value)


class TestGuardChain:
    def test_empty_chain_passes(self) -> None:
        chain = GuardChain()
        result = chain.check(_patch())
        assert result.passed

    def test_single_guard_pass(self) -> None:
        chain = GuardChain(ConfidenceGuard(floor=0.75))
        assert chain.check(_patch(0.80)).passed

    def test_single_guard_fail(self) -> None:
        chain = GuardChain(ConfidenceGuard(floor=0.75))
        with pytest.raises(GuardViolation):
            chain.check(_patch(0.70))

    def test_multiple_guards_all_pass(self) -> None:
        chain = GuardChain(
            ConfidenceGuard(floor=0.50),
            CommitSafetyGuard(confidence_floor=0.60),
        )
        result = chain.check(_patch(0.80))
        assert result.passed

    def test_multiple_guards_first_fails(self) -> None:
        """The first guard should raise; the second should not be called."""
        second_called = []

        class TrackingGuard:
            def check(self, subject: object) -> GuardResult:
                second_called.append(True)
                return GuardResult(passed=True)

        chain = GuardChain(ConfidenceGuard(floor=0.99), TrackingGuard())
        with pytest.raises(GuardViolation):
            chain.check(_patch(0.50))

        assert not second_called, "Second guard should not have been called"

    def test_multiple_guards_second_fails(self) -> None:
        chain = GuardChain(
            ConfidenceGuard(floor=0.50),   # passes
            ScopeGuard(max_diff_lines=1),  # fails (diff is ">1 lines")
        )
        patch = Patch(file="a.py", diff="+line1\n+line2\n+line3", confidence=0.9, is_safe_to_autocommit=True)
        with pytest.raises(GuardViolation) as exc_info:
            chain.check(patch)
        assert "ScopeGuard" in str(exc_info.value)

    def test_add_returns_new_chain(self) -> None:
        chain1 = GuardChain(ConfidenceGuard(floor=0.50))
        chain2 = chain1.add(ConfidenceGuard(floor=0.60))
        # chain2 is a new object
        assert chain2 is not chain1
        assert len(chain2.guards) == 2

    def test_guard_result_passed_true(self) -> None:
        result = GuardResult(passed=True)
        assert result.passed

    def test_guard_result_has_message(self) -> None:
        result = GuardResult(passed=True, message="All clear")
        assert result.message == "All clear"
