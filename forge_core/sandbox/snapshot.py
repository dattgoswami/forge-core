"""SandboxSnapshot — workspace snapshot and restore for clean-state test runs."""
from __future__ import annotations

import asyncio
import os
import shutil
import tempfile
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path


@dataclass
class SandboxSnapshot:
    """
    A point-in-time copy of a sandbox workspace directory.

    Capturing creates a temporary directory with a full copy of the workspace.
    Restoring overwrites the workspace with that copy, returning it to the
    exact state at capture time.

    Use this to run tests against a known-good state and restore if they
    modify the workspace::

        snapshot = await SandboxSnapshot.capture(repo_path)
        result = await sandbox.run_tests()
        await snapshot.restore()   # workspace is clean again
    """

    repo_path: str
    _snapshot_dir: str
    captured_at: datetime

    @classmethod
    async def capture(cls, repo_path: str) -> "SandboxSnapshot":
        """
        Copy the workspace at `repo_path` to a temporary directory.
        Returns a SandboxSnapshot that can later restore the workspace.
        """

        def _copy() -> str:
            dest = tempfile.mkdtemp(prefix="forge_snapshot_")
            _copytree_safe(repo_path, dest)
            return dest

        snapshot_dir = await asyncio.to_thread(_copy)
        return cls(
            repo_path=repo_path,
            _snapshot_dir=snapshot_dir,
            captured_at=datetime.now(tz=timezone.utc),
        )

    async def restore(self) -> None:
        """
        Overwrite the workspace with the snapshot contents.
        Files that exist in the workspace but not in the snapshot are removed.
        """

        def _restore() -> None:
            workspace = Path(self.repo_path)
            snapshot = Path(self._snapshot_dir)

            # Remove current workspace contents
            for item in workspace.iterdir():
                if item.is_dir() and not item.is_symlink():
                    shutil.rmtree(item)
                else:
                    item.unlink(missing_ok=True)

            # Copy snapshot back
            _copytree_safe(str(snapshot), str(workspace))

        await asyncio.to_thread(_restore)

    async def cleanup(self) -> None:
        """Delete the temporary snapshot directory to free disk space."""

        def _remove() -> None:
            shutil.rmtree(self._snapshot_dir, ignore_errors=True)

        await asyncio.to_thread(_remove)

    async def __aenter__(self) -> "SandboxSnapshot":
        return self

    async def __aexit__(self, *args: object) -> None:
        await self.cleanup()

    @property
    def age_seconds(self) -> float:
        return (datetime.now(tz=timezone.utc) - self.captured_at).total_seconds()


def _copytree_safe(src: str, dst: str) -> None:
    """
    Copy directory tree from src into dst, skipping unreadable files.
    Unlike shutil.copytree, dst must already exist.
    """
    src_path = Path(src)
    dst_path = Path(dst)
    dst_path.mkdir(parents=True, exist_ok=True)

    for item in src_path.iterdir():
        src_item = item
        dst_item = dst_path / item.name
        try:
            if src_item.is_symlink():
                if dst_item.exists():
                    dst_item.unlink()
                os.symlink(os.readlink(src_item), dst_item)
            elif src_item.is_dir():
                _copytree_safe(str(src_item), str(dst_item))
            else:
                shutil.copy2(str(src_item), str(dst_item))
        except (PermissionError, OSError):
            # Skip unreadable files gracefully
            pass
