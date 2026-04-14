"""Tests for RunMetrics and AggregateMetrics."""
import pytest

from forge_core.evals.metrics import AggregateMetrics, RunMetrics


def _run(
    succeeded: bool = True,
    passed_first: bool = True,
    repairs: int = 0,
    duration: float = 10.0,
    tokens: int = 1000,
    cost: float = 0.01,
    guardrail_trips: int = 0,
    hitl_rejections: int = 0,
    pr_accepted: bool | None = None,
) -> RunMetrics:
    return RunMetrics(
        succeeded=succeeded,
        tests_passed_first_attempt=passed_first,
        repair_attempts_needed=repairs,
        total_duration_seconds=duration,
        total_tokens_used=tokens,
        total_cost_usd=cost,
        guardrail_trips=guardrail_trips,
        hitl_rejections=hitl_rejections,
        pr_accepted_by_human=pr_accepted,
    )


class TestRunMetrics:
    def test_defaults(self) -> None:
        m = RunMetrics()
        assert not m.succeeded
        assert not m.tests_passed_first_attempt
        assert m.repair_attempts_needed == 0
        assert m.total_cost_usd == 0.0

    def test_aggregate_delegates(self) -> None:
        runs = [_run(succeeded=True), _run(succeeded=False)]
        agg = RunMetrics.aggregate(runs)
        assert isinstance(agg, AggregateMetrics)
        assert agg.run_count == 2


class TestAggregateMetrics:
    def test_empty_runs(self) -> None:
        agg = AggregateMetrics.from_runs([])
        assert agg.run_count == 0
        assert agg.success_rate == 0.0

    def test_all_succeeded(self) -> None:
        runs = [_run(succeeded=True) for _ in range(5)]
        agg = AggregateMetrics.from_runs(runs)
        assert agg.success_rate == pytest.approx(1.0)

    def test_none_succeeded(self) -> None:
        runs = [_run(succeeded=False) for _ in range(3)]
        agg = AggregateMetrics.from_runs(runs)
        assert agg.success_rate == pytest.approx(0.0)

    def test_partial_success(self) -> None:
        runs = [_run(succeeded=True), _run(succeeded=True), _run(succeeded=False)]
        agg = AggregateMetrics.from_runs(runs)
        assert agg.success_rate == pytest.approx(2 / 3)

    def test_pass_at_first_attempt_rate(self) -> None:
        runs = [_run(passed_first=True), _run(passed_first=True), _run(passed_first=False)]
        agg = AggregateMetrics.from_runs(runs)
        assert agg.pass_at_first_attempt_rate == pytest.approx(2 / 3)

    def test_mean_repair_attempts(self) -> None:
        runs = [_run(repairs=0), _run(repairs=2), _run(repairs=4)]
        agg = AggregateMetrics.from_runs(runs)
        assert agg.mean_repair_attempts == pytest.approx(2.0)

    def test_total_cost(self) -> None:
        runs = [_run(cost=0.10), _run(cost=0.20), _run(cost=0.30)]
        agg = AggregateMetrics.from_runs(runs)
        assert agg.total_cost_usd == pytest.approx(0.60)
        assert agg.mean_cost_usd == pytest.approx(0.20)

    def test_total_tokens(self) -> None:
        runs = [_run(tokens=1000), _run(tokens=2000)]
        agg = AggregateMetrics.from_runs(runs)
        assert agg.total_tokens_used == 3000
        assert agg.mean_tokens_per_run == pytest.approx(1500.0)

    def test_guardrail_trips(self) -> None:
        runs = [_run(guardrail_trips=2), _run(guardrail_trips=3), _run(guardrail_trips=0)]
        agg = AggregateMetrics.from_runs(runs)
        assert agg.total_guardrail_trips == 5
        assert agg.guardrail_trip_rate == pytest.approx(5 / 3)

    def test_mean_duration(self) -> None:
        runs = [_run(duration=10.0), _run(duration=20.0), _run(duration=30.0)]
        agg = AggregateMetrics.from_runs(runs)
        assert agg.mean_duration_seconds == pytest.approx(20.0)
        assert agg.median_duration_seconds == pytest.approx(20.0)

    def test_human_acceptance_rate_with_data(self) -> None:
        runs = [
            _run(pr_accepted=True),
            _run(pr_accepted=True),
            _run(pr_accepted=False),
        ]
        agg = AggregateMetrics.from_runs(runs)
        assert agg.human_acceptance_rate == pytest.approx(2 / 3)

    def test_human_acceptance_rate_none_when_no_hitl(self) -> None:
        runs = [_run(pr_accepted=None), _run(pr_accepted=None)]
        agg = AggregateMetrics.from_runs(runs)
        assert agg.human_acceptance_rate is None

    def test_summary_lines_non_empty(self) -> None:
        agg = AggregateMetrics.from_runs([_run()])
        lines = agg.summary_lines()
        assert len(lines) > 0
        assert any("Success" in line for line in lines)
