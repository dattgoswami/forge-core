"""VerificationReport, TestResult, LinterResult — output of the Verifier agent."""
from __future__ import annotations

from enum import Enum
from typing import List

from pydantic import BaseModel, Field


class TestStatus(str, Enum):
    PASSED = "passed"
    FAILED = "failed"
    ERROR = "error"
    SKIPPED = "skipped"


class TestResult(BaseModel):
    name: str = Field(description="Fully-qualified test name (e.g. tests/test_foo.py::test_bar).")
    status: TestStatus
    duration_ms: float = Field(ge=0)
    error_output: str | None = Field(
        default=None,
        description="Captured output when the test failed or errored.",
    )

    @property
    def passed(self) -> bool:
        return self.status == TestStatus.PASSED


class LinterResult(BaseModel):
    tool: str = Field(description="Linter tool name, e.g. 'ruff', 'flake8'.")
    passed: bool
    findings_count: int = Field(default=0, ge=0)
    output: str = Field(default="", description="Raw linter output.")


class TypeCheckResult(BaseModel):
    tool: str = Field(description="Type checker name, e.g. 'mypy', 'pyright'.")
    passed: bool
    error_count: int = Field(default=0, ge=0)
    output: str = Field(default="", description="Raw type-checker output.")


class VerificationReport(BaseModel):
    test_results: List[TestResult] = Field(default_factory=list)
    linter_results: List[LinterResult] = Field(default_factory=list)
    type_check_result: TypeCheckResult | None = None

    @property
    def passed(self) -> bool:
        """True only if ALL tests, linters, and type checks pass."""
        tests_ok = all(r.passed for r in self.test_results)
        linters_ok = all(r.passed for r in self.linter_results)
        types_ok = self.type_check_result is None or self.type_check_result.passed
        return tests_ok and linters_ok and types_ok

    @property
    def failed_tests(self) -> list[TestResult]:
        return [r for r in self.test_results if not r.passed]

    @property
    def total_tests(self) -> int:
        return len(self.test_results)

    @property
    def passed_tests(self) -> int:
        return sum(1 for r in self.test_results if r.passed)

    @property
    def total_linter_findings(self) -> int:
        return sum(r.findings_count for r in self.linter_results)

    def summary(self) -> str:
        lines = [
            f"Tests: {self.passed_tests}/{self.total_tests} passed",
            f"Linters: {'pass' if all(r.passed for r in self.linter_results) else 'fail'} "
            f"({self.total_linter_findings} findings)",
        ]
        if self.type_check_result:
            lines.append(
                f"Types: {'pass' if self.type_check_result.passed else 'fail'} "
                f"({self.type_check_result.error_count} errors)"
            )
        return " | ".join(lines)
