"""Tests for SWEBenchEvaluator and issue loading."""
import json

import pytest

from forge_core.evals.swe_bench import SWEBenchIssue, SWEBenchEvaluator, load_swe_bench_issues


def _write_issue_set(tmp_path, issues: list[dict]) -> str:
    path = tmp_path / "issues.json"
    path.write_text(json.dumps(issues), encoding="utf-8")
    return str(path)


_SAMPLE_ISSUES = [
    {
        "instance_id": "django__django-12345",
        "repo": "django/django",
        "issue_url": "https://github.com/django/django/issues/12345",
        "problem_statement": "When calling X, Y happens instead of Z.",
        "base_commit": "abc123def456",
        "patch": "--- a/file.py\n+++ b/file.py\n@@ -1 +1 @@\n-old\n+new",
        "test_patch": "--- a/tests/test_file.py\n+++ b/tests/test_file.py",
    },
    {
        "instance_id": "django__django-99999",
        "repo": "django/django",
        "issue_url": "https://github.com/django/django/issues/99999",
        "problem_statement": "Second issue description.",
        "base_commit": "deadbeef",
    },
]


class TestLoadSWEBenchIssues:
    def test_loads_all_issues(self, tmp_path) -> None:
        path = _write_issue_set(tmp_path, _SAMPLE_ISSUES)
        issues = load_swe_bench_issues(path)
        assert len(issues) == 2

    def test_issue_fields_populated(self, tmp_path) -> None:
        path = _write_issue_set(tmp_path, _SAMPLE_ISSUES)
        issues = load_swe_bench_issues(path)
        first = issues[0]
        assert first.instance_id == "django__django-12345"
        assert first.repo == "django/django"
        assert "django/django/issues/12345" in first.issue_url
        assert first.base_commit == "abc123def456"

    def test_optional_fields_default_to_none(self, tmp_path) -> None:
        path = _write_issue_set(tmp_path, _SAMPLE_ISSUES)
        issues = load_swe_bench_issues(path)
        # Second issue has no patch or test_patch
        second = issues[1]
        assert second.patch is None
        assert second.test_patch is None

    def test_patch_field_populated(self, tmp_path) -> None:
        path = _write_issue_set(tmp_path, _SAMPLE_ISSUES)
        issues = load_swe_bench_issues(path)
        assert issues[0].patch is not None
        assert "old" in issues[0].patch

    def test_empty_issue_set(self, tmp_path) -> None:
        path = _write_issue_set(tmp_path, [])
        issues = load_swe_bench_issues(path)
        assert issues == []


class TestSWEBenchIssue:
    def test_dataclass_construction(self) -> None:
        issue = SWEBenchIssue(
            instance_id="foo__bar-1",
            repo="foo/bar",
            issue_url="https://github.com/foo/bar/issues/1",
            problem_statement="Problem.",
            base_commit="abc",
        )
        assert issue.instance_id == "foo__bar-1"
        assert issue.patch is None

    def test_with_patch(self) -> None:
        issue = SWEBenchIssue(
            instance_id="x",
            repo="a/b",
            issue_url="url",
            problem_statement="p",
            base_commit="c",
            patch="diff content",
        )
        assert issue.patch == "diff content"


class TestSWEBenchEvaluator:
    async def test_load_issues_from_path(self, tmp_path) -> None:
        from tests.evals.test_harness import StubAdapter

        path = _write_issue_set(tmp_path, _SAMPLE_ISSUES)
        evaluator = SWEBenchEvaluator(
            adapter=StubAdapter(),
            issue_set_path=path,
        )
        issues = evaluator.load_issues()
        assert len(issues) == 2

    async def test_issues_property_lazy_loads(self, tmp_path) -> None:
        from tests.evals.test_harness import StubAdapter

        path = _write_issue_set(tmp_path, _SAMPLE_ISSUES)
        evaluator = SWEBenchEvaluator(
            adapter=StubAdapter(),
            issue_set_path=path,
        )
        # Access before explicit load
        issues = evaluator.issues
        assert len(issues) == 2

    async def test_run_returns_eval_report(self, tmp_path) -> None:
        from tests.evals.test_harness import StubAdapter

        path = _write_issue_set(tmp_path, _SAMPLE_ISSUES)
        evaluator = SWEBenchEvaluator(
            adapter=StubAdapter(),
            issue_set_path=path,
        )
        report = await evaluator.run()
        assert report.issue_count == 2
        assert report.adapter_name == "StubAdapter"
