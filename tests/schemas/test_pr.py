"""Tests for forge_core.schemas.pr."""
from datetime import datetime, timezone

import pytest
from pydantic import ValidationError

from forge_core.schemas.pr import (
    CommitMetadata,
    FileDiff,
    Patch,
    PRComment,
    PRDiff,
    PRDraft,
    PRMetadata,
    RepoFile,
)


def _now() -> datetime:
    return datetime.now(tz=timezone.utc)


class TestPatch:
    def test_basic_construction(self) -> None:
        p = Patch(file="src/a.py", diff="--- a\n+++ b", confidence=0.85, is_safe_to_autocommit=True)
        assert p.confidence == 0.85
        assert p.is_safe_to_autocommit

    def test_confidence_out_of_range_raises(self) -> None:
        with pytest.raises(ValidationError):
            Patch(file="x.py", diff="", confidence=1.5, is_safe_to_autocommit=False)

    def test_confidence_negative_raises(self) -> None:
        with pytest.raises(ValidationError):
            Patch(file="x.py", diff="", confidence=-0.1, is_safe_to_autocommit=False)

    def test_diff_line_count(self) -> None:
        diff = "line1\nline2\nline3"
        p = Patch(file="a.py", diff=diff, confidence=0.9, is_safe_to_autocommit=True)
        assert p.diff_line_count == 3

    def test_defaults(self) -> None:
        p = Patch(file="a.py", diff="", confidence=0.8)
        assert not p.is_safe_to_autocommit


class TestPRDraft:
    def test_affected_files(self) -> None:
        draft = PRDraft(
            title="Fix",
            body="Body",
            patches=[
                Patch(file="a.py", diff="d1", confidence=0.9, is_safe_to_autocommit=True),
                Patch(file="b.py", diff="d2", confidence=0.8, is_safe_to_autocommit=True),
            ],
            branch="fix/issue-1",
        )
        assert draft.affected_files == ["a.py", "b.py"]

    def test_min_confidence(self) -> None:
        draft = PRDraft(
            title="Fix",
            body="B",
            patches=[
                Patch(file="a.py", diff="", confidence=0.9, is_safe_to_autocommit=True),
                Patch(file="b.py", diff="", confidence=0.6, is_safe_to_autocommit=True),
            ],
            branch="fix/x",
        )
        assert draft.min_confidence() == pytest.approx(0.6)

    def test_empty_patches_min_confidence(self) -> None:
        draft = PRDraft(title="T", body="B", patches=[], branch="b")
        assert draft.min_confidence() == 1.0

    def test_default_base_branch(self) -> None:
        draft = PRDraft(title="T", body="B", patches=[], branch="fix/x")
        assert draft.base_branch == "main"


class TestPRDiff:
    def test_total_changes(self) -> None:
        diff = PRDiff(
            pr_url="https://github.com/a/b/pull/1",
            title="PR",
            base_sha="abc",
            head_sha="def",
            files=[
                FileDiff(filename="a.py", status="modified", additions=5, deletions=3),
                FileDiff(filename="b.py", status="added", additions=20, deletions=0),
            ],
        )
        assert diff.total_changes() == 28

    def test_changed_files(self) -> None:
        diff = PRDiff(
            pr_url="url",
            title="T",
            base_sha="a",
            head_sha="b",
            files=[FileDiff(filename="x.py", status="modified", additions=1, deletions=1)],
        )
        assert diff.changed_files() == ["x.py"]


class TestPRMetadata:
    def test_construction(self) -> None:
        now = _now()
        meta = PRMetadata(
            number=42,
            title="Fix bug",
            body="Description",
            state="open",
            author="alice",
            base_branch="main",
            head_branch="fix/42",
            url="https://github.com/org/repo/pull/42",
            created_at=now,
            updated_at=now,
        )
        assert meta.number == 42
        assert meta.state == "open"


class TestPRComment:
    def test_optional_fields(self) -> None:
        c = PRComment(id="1", author="bob", body="LGTM", created_at=_now())
        assert c.in_reply_to is None
        assert c.file is None
        assert c.line is None
