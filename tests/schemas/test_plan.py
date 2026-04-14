"""Tests for forge_core.schemas.plan."""
import pytest
from pydantic import ValidationError

from forge_core.schemas.plan import AtomicTask, ImplementationPlan, RiskLevel


def _task(file: str = "src/a.py", size: int = 10) -> AtomicTask:
    return AtomicTask(
        file_path=file,
        instruction="Fix the null check.",
        expected_diff_size=size,
        test_implications="tests/test_a.py must pass",
    )


class TestAtomicTask:
    def test_construction(self) -> None:
        t = _task()
        assert t.file_path == "src/a.py"
        assert t.expected_diff_size == 10

    def test_negative_diff_size_raises(self) -> None:
        with pytest.raises(ValidationError):
            AtomicTask(
                file_path="x.py",
                instruction="...",
                expected_diff_size=-1,
                test_implications="none",
            )

    def test_zero_diff_size_raises(self) -> None:
        with pytest.raises(ValidationError):
            AtomicTask(
                file_path="x.py",
                instruction="...",
                expected_diff_size=0,
                test_implications="none",
            )


class TestImplementationPlan:
    def test_low_risk_not_high_risk(self, implementation_plan: ImplementationPlan) -> None:
        assert not implementation_plan.high_risk()

    def test_high_risk_flag(self) -> None:
        plan = ImplementationPlan(
            tasks=[_task()],
            risk_level=RiskLevel.HIGH,
            rationale="Dangerous change.",
        )
        assert plan.high_risk()

    def test_total_expected_diff_lines(self) -> None:
        plan = ImplementationPlan(
            tasks=[_task("a.py", 5), _task("b.py", 15)],
            risk_level=RiskLevel.LOW,
            rationale="Two files.",
        )
        assert plan.total_expected_diff_lines == 20

    def test_affected_files(self) -> None:
        plan = ImplementationPlan(
            tasks=[_task("src/a.py"), _task("src/b.py")],
            risk_level=RiskLevel.LOW,
            rationale="Two files.",
        )
        assert plan.affected_files == ["src/a.py", "src/b.py"]

    def test_optional_token_cost(self) -> None:
        plan = ImplementationPlan(
            tasks=[_task()],
            risk_level=RiskLevel.MEDIUM,
            rationale="x",
        )
        assert plan.estimated_token_cost is None

    def test_round_trip_serialization(self, implementation_plan: ImplementationPlan) -> None:
        assert ImplementationPlan.model_validate(implementation_plan.model_dump()) == implementation_plan

    def test_empty_tasks_list(self) -> None:
        plan = ImplementationPlan(tasks=[], risk_level=RiskLevel.LOW, rationale="no-op")
        assert plan.total_expected_diff_lines == 0
        assert plan.affected_files == []
