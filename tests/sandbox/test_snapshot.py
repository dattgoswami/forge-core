"""Tests for SandboxSnapshot — workspace capture and restore."""
from __future__ import annotations

import pytest

from forge_core.sandbox.snapshot import SandboxSnapshot


class TestSandboxSnapshot:
    async def test_capture_creates_copy(self, tmp_path) -> None:
        workspace = tmp_path / "workspace"
        workspace.mkdir()
        (workspace / "file.py").write_text("original content")

        snapshot = await SandboxSnapshot.capture(str(workspace))

        # Snapshot dir should exist and contain the file
        from pathlib import Path
        snap_path = Path(snapshot._snapshot_dir)
        assert snap_path.exists()
        assert (snap_path / "file.py").exists()
        assert (snap_path / "file.py").read_text() == "original content"

        await snapshot.cleanup()

    async def test_restore_reverts_changes(self, tmp_path) -> None:
        workspace = tmp_path / "workspace"
        workspace.mkdir()
        (workspace / "file.py").write_text("original")

        snapshot = await SandboxSnapshot.capture(str(workspace))

        # Modify the workspace
        (workspace / "file.py").write_text("modified")
        (workspace / "new_file.txt").write_text("extra")

        # Restore
        await snapshot.restore()

        assert (workspace / "file.py").read_text() == "original"
        assert not (workspace / "new_file.txt").exists()

        await snapshot.cleanup()

    async def test_cleanup_removes_snapshot_dir(self, tmp_path) -> None:
        workspace = tmp_path / "workspace"
        workspace.mkdir()
        (workspace / "f.py").write_text("x")

        snapshot = await SandboxSnapshot.capture(str(workspace))
        snap_dir = snapshot._snapshot_dir

        await snapshot.cleanup()

        from pathlib import Path
        assert not Path(snap_dir).exists()

    async def test_context_manager_cleans_up(self, tmp_path) -> None:
        workspace = tmp_path / "workspace"
        workspace.mkdir()
        (workspace / "f.py").write_text("x")

        snap_dir = None
        async with await SandboxSnapshot.capture(str(workspace)) as snapshot:
            snap_dir = snapshot._snapshot_dir

        from pathlib import Path
        assert not Path(snap_dir).exists()

    async def test_nested_directories_captured(self, tmp_path) -> None:
        workspace = tmp_path / "workspace"
        (workspace / "src" / "sub").mkdir(parents=True)
        (workspace / "src" / "sub" / "deep.py").write_text("deep content")

        snapshot = await SandboxSnapshot.capture(str(workspace))

        from pathlib import Path
        snap = Path(snapshot._snapshot_dir)
        assert (snap / "src" / "sub" / "deep.py").read_text() == "deep content"

        await snapshot.cleanup()

    async def test_age_seconds_increases(self, tmp_path) -> None:
        workspace = tmp_path / "workspace"
        workspace.mkdir()

        snapshot = await SandboxSnapshot.capture(str(workspace))
        age = snapshot.age_seconds
        assert age >= 0.0

        await snapshot.cleanup()

    async def test_captured_at_is_set(self, tmp_path) -> None:
        workspace = tmp_path / "workspace"
        workspace.mkdir()

        from datetime import datetime, timezone
        before = datetime.now(tz=timezone.utc)
        snapshot = await SandboxSnapshot.capture(str(workspace))
        after = datetime.now(tz=timezone.utc)

        assert before <= snapshot.captured_at <= after

        await snapshot.cleanup()

    async def test_restore_removes_extra_files(self, tmp_path) -> None:
        workspace = tmp_path / "workspace"
        workspace.mkdir()
        (workspace / "keep.py").write_text("keep")

        snapshot = await SandboxSnapshot.capture(str(workspace))

        # Add a file that wasn't in the snapshot
        (workspace / "extra.py").write_text("extra")

        await snapshot.restore()

        # extra.py should be gone
        assert not (workspace / "extra.py").exists()
        assert (workspace / "keep.py").read_text() == "keep"

        await snapshot.cleanup()
