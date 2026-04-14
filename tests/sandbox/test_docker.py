"""
Tests for DockerSandbox.

CRITICAL: The _assert_within_workspace method is a zero-tolerance safety boundary.
These tests MUST pass regardless of whether Docker is installed.
Docker-dependent tests are marked with @pytest.mark.docker and skipped by default.
"""
from __future__ import annotations

import pathlib

import pytest

from forge_core.sandbox.docker import DockerSandbox, SandboxViolation


# ---------------------------------------------------------------------------
# Workspace boundary tests — NO Docker required
# ---------------------------------------------------------------------------


class TestAssertWithinWorkspace:
    """
    Zero-tolerance tests for the sandbox escape prevention.
    These test that _assert_within_workspace correctly rejects any
    write path that resolves outside the repo_path workspace.
    """

    def _sandbox(self, tmp_path: pathlib.Path) -> DockerSandbox:
        return DockerSandbox(repo_path=str(tmp_path))

    def test_path_inside_workspace_passes(self, tmp_path: pathlib.Path) -> None:
        sb = self._sandbox(tmp_path)
        inside = str(tmp_path / "src" / "utils.py")
        # Should not raise
        sb._assert_within_workspace(inside)

    def test_workspace_root_itself_passes(self, tmp_path: pathlib.Path) -> None:
        sb = self._sandbox(tmp_path)
        sb._assert_within_workspace(str(tmp_path))

    def test_nested_path_inside_passes(self, tmp_path: pathlib.Path) -> None:
        sb = self._sandbox(tmp_path)
        nested = str(tmp_path / "a" / "b" / "c" / "deep.py")
        sb._assert_within_workspace(nested)

    def test_path_outside_workspace_blocked(self, tmp_path: pathlib.Path) -> None:
        sb = self._sandbox(tmp_path)
        outside = "/etc/passwd"
        with pytest.raises(SandboxViolation, match="outside workspace"):
            sb._assert_within_workspace(outside)

    def test_path_traversal_blocked(self, tmp_path: pathlib.Path) -> None:
        """
        SECURITY: ../../../etc/passwd must be rejected even if it starts with repo_path.
        """
        sb = self._sandbox(tmp_path)
        traversal = str(tmp_path / ".." / ".." / "etc" / "passwd")
        with pytest.raises(SandboxViolation, match="outside workspace"):
            sb._assert_within_workspace(traversal)

    def test_path_traversal_deep(self, tmp_path: pathlib.Path) -> None:
        """Multiple levels of .. must all be caught."""
        sb = self._sandbox(tmp_path)
        for levels in range(1, 6):
            dots = "/".join([".."] * levels)
            path = str(tmp_path / dots / "etc" / "shadow")
            with pytest.raises(SandboxViolation):
                sb._assert_within_workspace(path)

    def test_sibling_directory_blocked(self, tmp_path: pathlib.Path) -> None:
        """A sibling of the workspace (same parent) must be blocked."""
        parent = tmp_path.parent
        sibling = str(parent / "sibling_dir" / "file.py")
        sb = self._sandbox(tmp_path)
        with pytest.raises(SandboxViolation):
            sb._assert_within_workspace(sibling)

    def test_prefix_trick_blocked(self, tmp_path: pathlib.Path) -> None:
        """
        /tmp/workspace_suffix is NOT inside /tmp/workspace.
        A simple startswith() check would be fooled; resolve() prevents this.
        """
        # Create the workspace and a sibling with a longer prefix name
        workspace = tmp_path / "workspace"
        workspace.mkdir()
        sibling = tmp_path / "workspace_evil"
        sibling.mkdir()

        sb = DockerSandbox(repo_path=str(workspace))
        evil_path = str(sibling / "evil.py")
        with pytest.raises(SandboxViolation):
            sb._assert_within_workspace(evil_path)

    def test_absolute_symlink_followed(self, tmp_path: pathlib.Path) -> None:
        """Symlinks pointing outside the workspace must be caught after resolution."""
        outside = tmp_path / "outside"
        outside.mkdir()
        target_file = outside / "secret.txt"
        target_file.write_text("secret")

        workspace = tmp_path / "workspace"
        workspace.mkdir()

        # Create a symlink inside workspace pointing outside
        symlink = workspace / "escape_link.txt"
        symlink.symlink_to(target_file)

        sb = DockerSandbox(repo_path=str(workspace))
        with pytest.raises(SandboxViolation):
            sb._assert_within_workspace(str(symlink))

    def test_resolved_root_is_correct(self, tmp_path: pathlib.Path) -> None:
        sb = self._sandbox(tmp_path)
        assert sb._resolved_root == tmp_path.resolve()


# ---------------------------------------------------------------------------
# Docker integration tests — skipped if Docker unavailable
# ---------------------------------------------------------------------------


@pytest.mark.docker
class TestDockerSandboxIntegration:
    """
    Integration tests that require a running Docker daemon.
    Run with: pytest -m docker
    """

    @pytest.fixture
    def workspace(self, tmp_path: pathlib.Path) -> pathlib.Path:
        (tmp_path / "hello.py").write_text("print('from sandbox')\n")
        return tmp_path

    async def test_run_simple_command(self, workspace: pathlib.Path) -> None:
        async with DockerSandbox(repo_path=str(workspace)) as sb:
            result = await sb.run(["echo", "hello"])
            assert result.passed
            assert "hello" in result.stdout

    async def test_write_file_in_workspace(self, workspace: pathlib.Path) -> None:
        async with DockerSandbox(repo_path=str(workspace)) as sb:
            await sb.write_file(str(workspace / "new.txt"), "content")
            assert (workspace / "new.txt").exists()

    async def test_write_outside_workspace_raises(self, workspace: pathlib.Path) -> None:
        async with DockerSandbox(repo_path=str(workspace)) as sb:
            with pytest.raises(SandboxViolation):
                await sb.write_file("/etc/evil.txt", "pwned")
