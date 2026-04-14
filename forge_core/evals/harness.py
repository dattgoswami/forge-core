"""ForgeEvaluator — runs any ForgeAdapter against an issue set and reports metrics."""
from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from datetime import datetime, timezone

from forge_core.adapters.base import ForgeAdapter, ForgeRunResult
from forge_core.evals.metrics import AggregateMetrics, RunMetrics


@dataclass
class EvalReport:
    """Aggregated evaluation results for one adapter run over an issue set."""

    adapter_name: str
    issue_count: int
    metrics: AggregateMetrics
    run_results: list[ForgeRunResult] = field(default_factory=list)
    evaluated_at: datetime = field(default_factory=lambda: datetime.now(tz=timezone.utc))

    def print_summary(self) -> None:
        print(f"\n{'='*60}")
        print(f"Eval Report — Adapter: {self.adapter_name}")
        print(f"Issues evaluated: {self.issue_count}")
        print(f"Evaluated at: {self.evaluated_at.isoformat()}")
        print("-" * 60)
        for line in self.metrics.summary_lines():
            print(f"  {line}")
        print("=" * 60)

    def to_dict(self) -> dict[str, object]:
        return {
            "adapter_name": self.adapter_name,
            "issue_count": self.issue_count,
            "evaluated_at": self.evaluated_at.isoformat(),
            "metrics": {
                "success_rate": self.metrics.success_rate,
                "pass_at_first_attempt_rate": self.metrics.pass_at_first_attempt_rate,
                "mean_duration_seconds": self.metrics.mean_duration_seconds,
                "total_cost_usd": self.metrics.total_cost_usd,
                "mean_cost_usd": self.metrics.mean_cost_usd,
                "total_tokens_used": self.metrics.total_tokens_used,
                "guardrail_trips": self.metrics.total_guardrail_trips,
            },
        }


class ForgeEvaluator:
    """
    Runs a ForgeAdapter implementation against a set of GitHub issue URLs and
    computes standardized RunMetrics.  Swap the adapter to compare frameworks.

    Example::

        evaluator = ForgeEvaluator(
            adapter=MyLangGraphAdapter(),
            issue_set=["https://github.com/org/repo/issues/42"],
        )
        report = await evaluator.run()
        report.print_summary()
    """

    def __init__(
        self,
        adapter: ForgeAdapter,
        issue_set: list[str],
        repo_path: str = ".",
        concurrency: int = 1,
    ) -> None:
        self.adapter = adapter
        self.issue_set = issue_set
        self.repo_path = repo_path
        self.concurrency = concurrency

    async def run(self) -> EvalReport:
        """Execute all issues and aggregate metrics into an EvalReport."""
        sem = asyncio.Semaphore(self.concurrency)
        run_results: list[ForgeRunResult] = []

        async def _run_one(issue_url: str) -> ForgeRunResult:
            async with sem:
                return await self.adapter.run(issue_url, self.repo_path)

        tasks = [_run_one(url) for url in self.issue_set]
        run_results = list(await asyncio.gather(*tasks, return_exceptions=False))

        run_metrics = [_result_to_metrics(r) for r in run_results]
        aggregate = AggregateMetrics.from_runs(run_metrics)

        return EvalReport(
            adapter_name=type(self.adapter).__name__,
            issue_count=len(self.issue_set),
            metrics=aggregate,
            run_results=run_results,
        )


def _result_to_metrics(result: ForgeRunResult) -> RunMetrics:
    return RunMetrics(
        tests_passed_first_attempt=result.succeeded and result.repair_attempts == 0,
        repair_attempts_needed=result.repair_attempts,
        pr_accepted_by_human=None,  # populated post-run via HITL flow
        total_duration_seconds=result.duration_seconds,
        total_tokens_used=result.tokens_used,
        total_cost_usd=result.cost_usd,
        guardrail_trips=result.guardrail_trips,
        hitl_rejections=result.hitl_rejections,
        succeeded=result.succeeded,
        error=result.error,
    )
