"""PR-related schemas: Patch, PRDraft, CommitMetadata, PRDiff, PRMetadata, PRComment, RepoFile."""
from __future__ import annotations

from datetime import datetime
from typing import List

from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Agent-produced artifacts
# ---------------------------------------------------------------------------


class Patch(BaseModel):
    """A single-file patch proposed by the Fix Agent."""

    file: str = Field(description="Relative file path within the repo workspace.")
    diff: str = Field(description="Unified diff format patch content.")
    confidence: float = Field(
        ge=0.0,
        le=1.0,
        description="Agent confidence in this patch (0.0–1.0). Used by guardrails.",
    )
    is_safe_to_autocommit: bool = Field(
        default=False,
        description="Fix Agent assertion that this patch is safe for auto-commit without HITL.",
    )

    @property
    def diff_line_count(self) -> int:
        return len(self.diff.splitlines())


class CommitMetadata(BaseModel):
    sha: str
    branch: str
    author: str
    timestamp: datetime
    message: str


class PRDraft(BaseModel):
    """The full PR artifact produced by the PR Authoring agent."""

    title: str
    body: str = Field(description="Full PR description in Markdown.")
    patches: List[Patch]
    branch: str = Field(description="Feature branch name to push.")
    base_branch: str = Field(default="main")
    labels: List[str] = Field(default_factory=list)

    def total_diff_lines(self) -> int:
        return sum(p.diff_line_count for p in self.patches)

    @property
    def affected_files(self) -> list[str]:
        return [p.file for p in self.patches]

    def min_confidence(self) -> float:
        if not self.patches:
            return 1.0
        return min(p.confidence for p in self.patches)


# ---------------------------------------------------------------------------
# GitHub API response types
# ---------------------------------------------------------------------------


class FileDiff(BaseModel):
    """One file's diff as returned by the GitHub API."""

    filename: str
    status: str = Field(description="'added', 'modified', 'removed', or 'renamed'.")
    additions: int = Field(ge=0)
    deletions: int = Field(ge=0)
    patch: str | None = Field(default=None, description="Unified diff content.")


class PRDiff(BaseModel):
    """Structured diff for a whole pull request."""

    pr_url: str
    title: str
    base_sha: str
    head_sha: str
    files: List[FileDiff] = Field(default_factory=list)

    def total_changes(self) -> int:
        return sum(f.additions + f.deletions for f in self.files)

    def changed_files(self) -> list[str]:
        return [f.filename for f in self.files]


class PRMetadata(BaseModel):
    """Metadata for a GitHub pull request (not the diff content)."""

    number: int
    title: str
    body: str | None
    state: str = Field(description="'open', 'closed', or 'merged'.")
    author: str
    base_branch: str
    head_branch: str
    url: str
    created_at: datetime
    updated_at: datetime


class PRComment(BaseModel):
    """A comment on a pull request."""

    id: str
    author: str
    body: str
    created_at: datetime
    in_reply_to: str | None = None
    file: str | None = Field(default=None, description="File path if this is an inline comment.")
    line: int | None = Field(default=None, description="Line number for inline comments.")


class RepoFile(BaseModel):
    """A file fetched from a GitHub repository at a specific SHA."""

    repo_url: str
    path: str
    sha: str
    content: str
    encoding: str = "utf-8"
    size_bytes: int = Field(ge=0)
