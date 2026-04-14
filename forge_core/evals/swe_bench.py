"""SWEBenchEvaluator — ForgeEvaluator integration with SWE-bench Verified."""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from forge_core.adapters.base import ForgeAdapter
from forge_core.evals.harness import EvalReport, ForgeEvaluator


@dataclass
class SWEBenchIssue:
    """One row from the SWE-bench dataset."""

    instance_id: str
    repo: str
    issue_url: str
    problem_statement: str
    base_commit: str
    patch: str | None = None  # gold patch for scoring
    test_patch: str | None = None


class SWEBenchEvaluator:
    """
    Runs a ForgeAdapter against a JSON file of SWE-bench issues and
    produces an EvalReport.

    The issue set JSON file format (one entry per issue)::

        [
          {
            "instance_id": "django__django-12345",
            "repo": "django/django",
            "issue_url": "https://github.com/django/django/issues/12345",
            "problem_statement": "...",
            "base_commit": "abc123",
            "patch": "...",
            "test_patch": "..."
          }
        ]

    This format is compatible with SWE-bench Verified's public dataset schema.
    """

    def __init__(
        self,
        adapter: ForgeAdapter,
        issue_set_path: str,
        repo_base_dir: str = "/tmp/forge_repos",
        split: str = "verified",
        concurrency: int = 1,
    ) -> None:
        self.adapter = adapter
        self.issue_set_path = issue_set_path
        self.repo_base_dir = repo_base_dir
        self.split = split
        self.concurrency = concurrency
        self._issues: list[SWEBenchIssue] = []

    def load_issues(self) -> list[SWEBenchIssue]:
        """Load and parse the issue set JSON file."""
        raw = json.loads(Path(self.issue_set_path).read_text(encoding="utf-8"))
        self._issues = [
            SWEBenchIssue(
                instance_id=entry["instance_id"],
                repo=entry["repo"],
                issue_url=entry["issue_url"],
                problem_statement=entry["problem_statement"],
                base_commit=entry["base_commit"],
                patch=entry.get("patch"),
                test_patch=entry.get("test_patch"),
            )
            for entry in raw
        ]
        return self._issues

    async def run(self) -> EvalReport:
        """Load issues and execute the adapter against all of them."""
        issues = self.load_issues()
        issue_urls = [i.issue_url for i in issues]
        evaluator = ForgeEvaluator(
            adapter=self.adapter,
            issue_set=issue_urls,
            concurrency=self.concurrency,
        )
        return await evaluator.run()

    @property
    def issues(self) -> list[SWEBenchIssue]:
        if not self._issues:
            self.load_issues()
        return self._issues


def load_swe_bench_issues(path: str) -> list[SWEBenchIssue]:
    """Convenience loader for SWE-bench JSON issue sets."""
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    return [
        SWEBenchIssue(
            instance_id=entry["instance_id"],
            repo=entry["repo"],
            issue_url=entry["issue_url"],
            problem_statement=entry["problem_statement"],
            base_commit=entry["base_commit"],
            patch=entry.get("patch"),
            test_patch=entry.get("test_patch"),
        )
        for entry in raw
    ]
