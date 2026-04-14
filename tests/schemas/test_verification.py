"""Tests for forge_core.schemas.verification."""
from forge_core.schemas.verification import (
    LinterResult,
    TestResult,
    TestStatus,
    TypeCheckResult,
    VerificationReport,
)


def _passed_test(name: str = "test_foo") -> TestResult:
    return TestResult(name=name, status=TestStatus.PASSED, duration_ms=10.0)


def _failed_test(name: str = "test_bar") -> TestResult:
    return TestResult(name=name, status=TestStatus.FAILED, duration_ms=5.0, error_output="AssertionError")


class TestTestResult:
    def test_passed_property(self) -> None:
        assert _passed_test().passed

    def test_failed_property(self) -> None:
        assert not _failed_test().passed

    def test_error_output_none_on_success(self) -> None:
        assert _passed_test().error_output is None


class TestVerificationReport:
    def test_all_pass(self) -> None:
        report = VerificationReport(
            test_results=[_passed_test(), _passed_test("test_bar")],
            linter_results=[LinterResult(tool="ruff", passed=True, findings_count=0)],
            type_check_result=TypeCheckResult(tool="mypy", passed=True, error_count=0),
        )
        assert report.passed

    def test_fails_if_any_test_fails(self) -> None:
        report = VerificationReport(
            test_results=[_passed_test(), _failed_test()],
            linter_results=[LinterResult(tool="ruff", passed=True)],
        )
        assert not report.passed

    def test_fails_if_linter_fails(self) -> None:
        report = VerificationReport(
            test_results=[_passed_test()],
            linter_results=[LinterResult(tool="ruff", passed=False, findings_count=3)],
        )
        assert not report.passed

    def test_fails_if_type_check_fails(self) -> None:
        report = VerificationReport(
            test_results=[_passed_test()],
            linter_results=[LinterResult(tool="ruff", passed=True)],
            type_check_result=TypeCheckResult(tool="mypy", passed=False, error_count=2),
        )
        assert not report.passed

    def test_no_type_check_still_passes(self) -> None:
        report = VerificationReport(
            test_results=[_passed_test()],
            linter_results=[LinterResult(tool="ruff", passed=True)],
        )
        assert report.passed

    def test_failed_tests(self) -> None:
        report = VerificationReport(
            test_results=[_passed_test(), _failed_test(), _failed_test("test_baz")]
        )
        assert len(report.failed_tests) == 2

    def test_counts(self) -> None:
        report = VerificationReport(
            test_results=[_passed_test(), _failed_test(), _passed_test("t3")]
        )
        assert report.total_tests == 3
        assert report.passed_tests == 2

    def test_total_linter_findings(self) -> None:
        report = VerificationReport(
            linter_results=[
                LinterResult(tool="ruff", passed=False, findings_count=3),
                LinterResult(tool="flake8", passed=False, findings_count=7),
            ]
        )
        assert report.total_linter_findings == 10

    def test_summary_string(self) -> None:
        report = VerificationReport(
            test_results=[_passed_test(), _passed_test("t2")],
            linter_results=[LinterResult(tool="ruff", passed=True, findings_count=0)],
            type_check_result=TypeCheckResult(tool="mypy", passed=True, error_count=0),
        )
        summary = report.summary()
        assert "2/2" in summary
        assert "pass" in summary

    def test_empty_report_passes(self) -> None:
        report = VerificationReport()
        assert report.passed
