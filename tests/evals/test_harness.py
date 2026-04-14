"""Tests for ForgeEvaluator — harness orchestration and report generation."""
from __future__ import annotations

import pytest

from forge_core.adapters.base import ForgeAdapter, ForgeRunResult
from forge_core.evals.harness import EvalReport, ForgeEvaluator
from forge_core.schemas.plan import ImplementationPlan, RiskLevel, AtomicTask
from forge_core.schemas.verification import VerificationReport


class StubAdapter(ForgeAdapter):
    """Minimal adapter for testing the evaluator harness."""

    def __init__(self, succeed: bool = True, cost: float = 0.10, tokens: int = 500) -> None:
        self._succeed = succeed
        self._cost = cost
        self._tokens = tokens

    async def run(self, issue_url: str, repo_path: str) -> ForgeRunResult:
        return ForgeRunResult(
            issue_url=issue_url,
            succeeded=self._succeed,
            duration_seconds=5.0,
            tokens_used=self._tokens,
            cost_usd=self._cost,
            guardrail_trips=0,
            hitl_rejections=0,
            repair_attempts=0,
        )

    async def get_plan(self, issue_url: str, repo_path: str) -> ImplementationPlan:
        return ImplementationPlan(
            tasks=[AtomicTask(file_path="x.py", instruction="fix", expected_diff_size=5, test_implications="none")],
            risk_level=RiskLevel.LOW,
            rationale="stub",
        )

    async def verify(self, repo_path: str, branch: str) -> VerificationReport:
        return VerificationReport()


class FailingAdapter(ForgeAdapter):
    async def run(self, issue_url: str, repo_path: str) -> ForgeRunResult:
        return ForgeRunResult(issue_url=issue_url, succeeded=False, error="simulated failure")

    async def get_plan(self, issue_url: str, repo_path: str) -> ImplementationPlan:
        raise NotImplementedError

    async def verify(self, repo_path: str, branch: str) -> VerificationReport:
        raise NotImplementedError


class TestForgeEvaluator:
    async def test_empty_issue_set(self) -> None:
        evaluator = ForgeEvaluator(adapter=StubAdapter(), issue_set=[])
        report = await evaluator.run()
        assert report.issue_count == 0
        assert report.run_results == []

    async def test_single_issue_success(self) -> None:
        evaluator = ForgeEvaluator(
            adapter=StubAdapter(succeed=True),
            issue_set=["https://github.com/org/repo/issues/1"],
        )
        report = await evaluator.run()
        assert report.issue_count == 1
        assert report.metrics.success_rate == pytest.approx(1.0)
        assert report.metrics.run_count == 1

    async def test_multiple_issues(self) -> None:
        issues = [f"https://github.com/org/repo/issues/{i}" for i in range(5)]
        evaluator = ForgeEvaluator(adapter=StubAdapter(), issue_set=issues)
        report = await evaluator.run()
        assert report.issue_count == 5
        assert len(report.run_results) == 5

    async def test_adapter_name_in_report(self) -> None:
        evaluator = ForgeEvaluator(
            adapter=StubAdapter(),
            issue_set=["https://github.com/org/repo/issues/1"],
        )
        report = await evaluator.run()
        assert report.adapter_name == "StubAdapter"

    async def test_all_failed(self) -> None:
        issues = ["https://github.com/org/repo/issues/1"]
        evaluator = ForgeEvaluator(adapter=FailingAdapter(), issue_set=issues)
        report = await evaluator.run()
        assert report.metrics.success_rate == pytest.approx(0.0)

    async def test_cost_aggregated(self) -> None:
        issues = ["url1", "url2", "url3"]
        evaluator = ForgeEvaluator(
            adapter=StubAdapter(cost=0.10),
            issue_set=issues,
        )
        report = await evaluator.run()
        assert report.metrics.total_cost_usd == pytest.approx(0.30)

    async def test_report_has_timestamp(self) -> None:
        evaluator = ForgeEvaluator(adapter=StubAdapter(), issue_set=["url"])
        report = await evaluator.run()
        assert report.evaluated_at is not None

    async def test_to_dict_has_required_keys(self) -> None:
        evaluator = ForgeEvaluator(adapter=StubAdapter(), issue_set=["url"])
        report = await evaluator.run()
        d = report.to_dict()
        assert "adapter_name" in d
        assert "issue_count" in d
        assert "metrics" in d
        assert "evaluated_at" in d


class TestEvalReport:
    def _report(self) -> EvalReport:
        from forge_core.evals.metrics import AggregateMetrics
        from datetime import datetime, timezone

        return EvalReport(
            adapter_name="TestAdapter",
            issue_count=3,
            metrics=AggregateMetrics.from_runs([]),
            evaluated_at=datetime.now(tz=timezone.utc),
        )

    def test_print_summary_no_crash(self, capsys) -> None:
        report = self._report()
        report.print_summary()  # should not raise
        captured = capsys.readouterr()
        assert "TestAdapter" in captured.out

    def test_to_dict_structure(self) -> None:
        report = self._report()
        d = report.to_dict()
        assert d["adapter_name"] == "TestAdapter"
        assert d["issue_count"] == 3
        assert isinstance(d["metrics"], dict)
