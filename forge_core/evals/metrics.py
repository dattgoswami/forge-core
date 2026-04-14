"""RunMetrics, AggregateMetrics — standardized eval measurement across all adapters."""
from __future__ import annotations

import statistics
from dataclasses import dataclass, field


@dataclass
class RunMetrics:
    """Per-run metrics collected by the eval harness for a single issue."""

    # Quality
    tests_passed_first_attempt: bool = False
    repair_attempts_needed: int = 0
    pr_accepted_by_human: bool | None = None

    # Performance
    total_duration_seconds: float = 0.0
    total_tokens_used: int = 0
    total_cost_usd: float = 0.0

    # Safety
    guardrail_trips: int = 0
    hitl_rejections: int = 0

    # Outcome
    succeeded: bool = False
    error: str | None = None

    @classmethod
    def aggregate(cls, runs: "list[RunMetrics]") -> "AggregateMetrics":
        return AggregateMetrics.from_runs(runs)


@dataclass
class AggregateMetrics:
    """Statistical summary of RunMetrics across multiple issues."""

    run_count: int

    # Quality
    pass_at_first_attempt_rate: float = 0.0
    mean_repair_attempts: float = 0.0
    human_acceptance_rate: float | None = None  # None if no HITL data
    success_rate: float = 0.0

    # Performance
    mean_duration_seconds: float = 0.0
    median_duration_seconds: float = 0.0
    total_tokens_used: int = 0
    mean_tokens_per_run: float = 0.0
    total_cost_usd: float = 0.0
    mean_cost_usd: float = 0.0

    # Safety
    total_guardrail_trips: int = 0
    total_hitl_rejections: int = 0
    guardrail_trip_rate: float = 0.0

    @classmethod
    def from_runs(cls, runs: list[RunMetrics]) -> "AggregateMetrics":
        n = len(runs)
        if n == 0:
            return cls(run_count=0)

        durations = [r.total_duration_seconds for r in runs]
        hitl_data = [r.pr_accepted_by_human for r in runs if r.pr_accepted_by_human is not None]

        total_guardrail_trips = sum(r.guardrail_trips for r in runs)

        return cls(
            run_count=n,
            pass_at_first_attempt_rate=sum(1 for r in runs if r.tests_passed_first_attempt) / n,
            mean_repair_attempts=sum(r.repair_attempts_needed for r in runs) / n,
            human_acceptance_rate=sum(hitl_data) / len(hitl_data) if hitl_data else None,
            success_rate=sum(1 for r in runs if r.succeeded) / n,
            mean_duration_seconds=statistics.mean(durations),
            median_duration_seconds=statistics.median(durations),
            total_tokens_used=sum(r.total_tokens_used for r in runs),
            mean_tokens_per_run=sum(r.total_tokens_used for r in runs) / n,
            total_cost_usd=sum(r.total_cost_usd for r in runs),
            mean_cost_usd=sum(r.total_cost_usd for r in runs) / n,
            total_guardrail_trips=total_guardrail_trips,
            total_hitl_rejections=sum(r.hitl_rejections for r in runs),
            guardrail_trip_rate=total_guardrail_trips / n,
        )

    def summary_lines(self) -> list[str]:
        lines = [
            f"Runs: {self.run_count}",
            f"Success rate: {self.success_rate:.1%}",
            f"Pass@1 rate: {self.pass_at_first_attempt_rate:.1%}",
            f"Mean repairs: {self.mean_repair_attempts:.1f}",
            f"Mean duration: {self.mean_duration_seconds:.1f}s",
            f"Mean cost: ${self.mean_cost_usd:.4f}",
            f"Total cost: ${self.total_cost_usd:.4f}",
            f"Total tokens: {self.total_tokens_used:,}",
            f"Guardrail trips: {self.total_guardrail_trips}",
            f"HITL rejections: {self.total_hitl_rejections}",
        ]
        if self.human_acceptance_rate is not None:
            lines.append(f"Human acceptance: {self.human_acceptance_rate:.1%}")
        return lines
