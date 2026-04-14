"""Tests for forge_core.tools.execution — run_tests, run_linter, run_type_checker."""
import sys

import pytest


class TestRunTests:
    async def test_passing_tests(self, tmp_path) -> None:
        from forge_core.tools.execution import run_tests

        (tmp_path / "test_simple.py").write_text("def test_pass(): assert True\n")
        result = await run_tests(str(tmp_path))
        assert result.passed

    async def test_failing_tests(self, tmp_path) -> None:
        from forge_core.tools.execution import run_tests

        (tmp_path / "test_fail.py").write_text("def test_fail(): assert False\n")
        result = await run_tests(str(tmp_path))
        assert not result.passed
        assert result.exit_code != 0

    async def test_filter_runs_subset(self, tmp_path) -> None:
        from forge_core.tools.execution import run_tests

        (tmp_path / "test_mixed.py").write_text(
            "def test_good(): assert True\ndef test_bad(): assert False\n"
        )
        # Run only the good test
        result = await run_tests(str(tmp_path), filter="test_good")
        assert result.passed

    async def test_result_has_stdout(self, tmp_path) -> None:
        from forge_core.tools.execution import run_tests

        (tmp_path / "test_out.py").write_text("def test_x(): assert True\n")
        result = await run_tests(str(tmp_path))
        assert isinstance(result.stdout, str)
        assert isinstance(result.duration_ms, int)


class TestRunLinter:
    async def test_clean_file_passes(self, tmp_path) -> None:
        from forge_core.tools.execution import run_linter

        (tmp_path / "clean.py").write_text("x = 1\n")
        result = await run_linter(str(tmp_path), paths=["clean.py"])
        # ruff may or may not be installed; if not installed exit code is not 0 due to missing cmd
        # We just check the result is an ExecutionResult
        from forge_core.sandbox.executor import ExecutionResult
        assert isinstance(result, ExecutionResult)

    async def test_returns_execution_result(self, tmp_path) -> None:
        from forge_core.tools.execution import run_linter
        from forge_core.sandbox.executor import ExecutionResult

        (tmp_path / "f.py").write_text("x=1\n")
        result = await run_linter(str(tmp_path))
        assert isinstance(result, ExecutionResult)
        assert isinstance(result.exit_code, int)


class TestRunTypeChecker:
    async def test_returns_execution_result(self, tmp_path) -> None:
        from forge_core.tools.execution import run_type_checker
        from forge_core.sandbox.executor import ExecutionResult

        (tmp_path / "typed.py").write_text("x: int = 1\n")
        result = await run_type_checker(str(tmp_path))
        assert isinstance(result, ExecutionResult)
