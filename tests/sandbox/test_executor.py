"""Tests for CommandExecutor — async subprocess execution."""
import sys

import pytest

from forge_core.sandbox.executor import CommandExecutor, ExecutionResult, ExecutionTimeout


class TestExecutionResult:
    def test_passed_when_exit_zero(self) -> None:
        r = ExecutionResult(stdout="ok", stderr="", exit_code=0, duration_ms=10)
        assert r.passed

    def test_not_passed_when_exit_nonzero(self) -> None:
        r = ExecutionResult(stdout="", stderr="err", exit_code=1, duration_ms=5)
        assert not r.passed

    def test_combined_output_both(self) -> None:
        r = ExecutionResult(stdout="out", stderr="err", exit_code=0, duration_ms=1)
        combined = r.combined_output()
        assert "out" in combined
        assert "err" in combined

    def test_combined_output_stdout_only(self) -> None:
        r = ExecutionResult(stdout="out", stderr="", exit_code=0, duration_ms=1)
        assert "out" in r.combined_output()

    def test_combined_output_empty(self) -> None:
        r = ExecutionResult(stdout="", stderr="", exit_code=0, duration_ms=1)
        assert r.combined_output() == ""


class TestCommandExecutor:
    async def test_successful_command(self) -> None:
        executor = CommandExecutor()
        result = await executor.run([sys.executable, "-c", "print('hello')"])
        assert result.passed
        assert "hello" in result.stdout

    async def test_failing_command(self) -> None:
        executor = CommandExecutor()
        result = await executor.run([sys.executable, "-c", "import sys; sys.exit(1)"])
        assert not result.passed
        assert result.exit_code == 1

    async def test_captures_stderr(self) -> None:
        executor = CommandExecutor()
        result = await executor.run(
            [sys.executable, "-c", "import sys; print('err', file=sys.stderr)"]
        )
        assert "err" in result.stderr

    async def test_respects_cwd(self, tmp_path) -> None:
        executor = CommandExecutor(cwd=str(tmp_path))
        result = await executor.run([sys.executable, "-c", "import os; print(os.getcwd())"])
        assert result.passed
        assert str(tmp_path.resolve()) in result.stdout

    async def test_cwd_override(self, tmp_path) -> None:
        other = tmp_path / "subdir"
        other.mkdir()
        executor = CommandExecutor(cwd=str(tmp_path))
        result = await executor.run(
            [sys.executable, "-c", "import os; print(os.getcwd())"],
            cwd=str(other),
        )
        assert str(other.resolve()) in result.stdout

    async def test_timeout_raises(self) -> None:
        executor = CommandExecutor(timeout_seconds=1)
        with pytest.raises(ExecutionTimeout) as exc_info:
            await executor.run([sys.executable, "-c", "import time; time.sleep(10)"])
        assert exc_info.value.timeout_seconds == 1

    async def test_timeout_override(self) -> None:
        executor = CommandExecutor(timeout_seconds=60)
        # Override to very short timeout
        with pytest.raises(ExecutionTimeout):
            await executor.run(
                [sys.executable, "-c", "import time; time.sleep(10)"],
                timeout=1,
            )

    async def test_duration_ms_is_positive(self) -> None:
        executor = CommandExecutor()
        result = await executor.run([sys.executable, "-c", "pass"])
        assert result.duration_ms >= 0

    async def test_env_variable_passed(self) -> None:
        executor = CommandExecutor()
        result = await executor.run(
            [sys.executable, "-c", "import os; print(os.environ.get('FORGE_TEST', ''))"],
            env={"FORGE_TEST": "hello_forge"},
        )
        assert "hello_forge" in result.stdout
