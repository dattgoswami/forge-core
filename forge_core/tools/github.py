"""GitHub API tools — fetch diffs, files, metadata; post comments; commit patches."""
from __future__ import annotations

import base64
import difflib
import os
import re
from datetime import datetime, timezone
from typing import Any
from urllib.parse import urlparse

import httpx

from forge_core.schemas.pr import (
    CommitMetadata,
    FileDiff,
    Patch,
    PRComment,
    PRDiff,
    PRMetadata,
    RepoFile,
)
from forge_core.tools.registry import forge_tool

# ---------------------------------------------------------------------------
# Exceptions
# ---------------------------------------------------------------------------


class GitHubAPIError(Exception):
    """Raised when a GitHub API request fails."""

    def __init__(self, status_code: int, message: str) -> None:
        self.status_code = status_code
        super().__init__(f"GitHub API {status_code}: {message}")


class ConfigurationError(Exception):
    """Raised when required configuration (e.g. GITHUB_TOKEN) is missing."""


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------


def _client() -> httpx.AsyncClient:
    token = os.environ.get("GITHUB_TOKEN")
    headers: dict[str, str] = {
        "Accept": "application/vnd.github.v3+json",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return httpx.AsyncClient(base_url="https://api.github.com", headers=headers, timeout=30.0)


_PR_URL_RE = re.compile(
    r"https?://github\.com/(?P<owner>[^/]+)/(?P<repo>[^/]+)/pull/(?P<number>\d+)"
)
_REPO_URL_RE = re.compile(
    r"https?://github\.com/(?P<owner>[^/]+)/(?P<repo>[^/]+)"
)


def _parse_pr_url(pr_url: str) -> tuple[str, str, int]:
    """Return (owner, repo, pr_number) from a GitHub PR URL."""
    m = _PR_URL_RE.match(pr_url.rstrip("/"))
    if not m:
        raise ValueError(f"Not a valid GitHub PR URL: {pr_url!r}")
    return m["owner"], m["repo"], int(m["number"])


def _parse_repo_url(repo_url: str) -> tuple[str, str]:
    """Return (owner, repo) from a GitHub repository URL."""
    m = _REPO_URL_RE.match(repo_url.rstrip("/"))
    if not m:
        raise ValueError(f"Not a valid GitHub repo URL: {repo_url!r}")
    return m["owner"], m["repo"]


async def _check(response: httpx.Response) -> dict[str, Any]:
    if response.status_code >= 400:
        try:
            detail = response.json().get("message", response.text)
        except Exception:
            detail = response.text
        raise GitHubAPIError(response.status_code, detail)
    return response.json()  # type: ignore[return-value]


def _parse_datetime(s: str) -> datetime:
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


# ---------------------------------------------------------------------------
# Tools
# ---------------------------------------------------------------------------


@forge_tool(
    risk="low",
    description="Fetch the raw unified diff for a GitHub pull request.",
    category="data",
)
async def fetch_pr_diff(pr_url: str) -> PRDiff:
    """Returns a structured diff with per-file breakdown."""
    owner, repo, number = _parse_pr_url(pr_url)
    async with _client() as client:
        meta_resp = await client.get(f"/repos/{owner}/{repo}/pulls/{number}")
        meta = await _check(meta_resp)

        files_resp = await client.get(
            f"/repos/{owner}/{repo}/pulls/{number}/files",
            params={"per_page": 100},
        )
        files_data = await _check(files_resp)

    file_diffs = [
        FileDiff(
            filename=f["filename"],
            status=f["status"],
            additions=f.get("additions", 0),
            deletions=f.get("deletions", 0),
            patch=f.get("patch"),
        )
        for f in files_data
    ]
    return PRDiff(
        pr_url=pr_url,
        title=meta["title"],
        base_sha=meta["base"]["sha"],
        head_sha=meta["head"]["sha"],
        files=file_diffs,
    )


@forge_tool(
    risk="low",
    description="Fetch a file from a GitHub repository at a specific commit SHA.",
    category="data",
)
async def fetch_repo_file(repo_url: str, path: str, sha: str) -> RepoFile:
    """Returns the decoded file content and metadata."""
    owner, repo = _parse_repo_url(repo_url)
    async with _client() as client:
        resp = await client.get(
            f"/repos/{owner}/{repo}/contents/{path}",
            params={"ref": sha},
        )
        data = await _check(resp)

    raw = base64.b64decode(data["content"].replace("\n", ""))
    return RepoFile(
        repo_url=repo_url,
        path=path,
        sha=data["sha"],
        content=raw.decode("utf-8", errors="replace"),
        size_bytes=data.get("size", len(raw)),
    )


@forge_tool(
    risk="low",
    description="Fetch metadata for a GitHub pull request (not the diff).",
    category="data",
)
async def fetch_pr_metadata(pr_url: str) -> PRMetadata:
    owner, repo, number = _parse_pr_url(pr_url)
    async with _client() as client:
        resp = await client.get(f"/repos/{owner}/{repo}/pulls/{number}")
        data = await _check(resp)

    return PRMetadata(
        number=data["number"],
        title=data["title"],
        body=data.get("body"),
        state=data["state"],
        author=data["user"]["login"],
        base_branch=data["base"]["ref"],
        head_branch=data["head"]["ref"],
        url=data["html_url"],
        created_at=_parse_datetime(data["created_at"]),
        updated_at=_parse_datetime(data["updated_at"]),
    )


@forge_tool(
    risk="low",
    description="List all review comments on a GitHub pull request.",
    category="data",
)
async def list_pr_comments(pr_url: str) -> list[PRComment]:
    owner, repo, number = _parse_pr_url(pr_url)
    async with _client() as client:
        resp = await client.get(
            f"/repos/{owner}/{repo}/pulls/{number}/comments",
            params={"per_page": 100},
        )
        data = await _check(resp)

    return [
        PRComment(
            id=str(c["id"]),
            author=c["user"]["login"],
            body=c["body"],
            created_at=_parse_datetime(c["created_at"]),
            in_reply_to=str(c["in_reply_to_id"]) if c.get("in_reply_to_id") else None,
            file=c.get("path"),
            line=c.get("line"),
        )
        for c in data
    ]


@forge_tool(
    risk="medium",
    description="Post a review comment to a GitHub pull request.",
    category="action",
)
async def post_pr_comment(
    pr_url: str,
    body: str,
    in_reply_to: str | None = None,
) -> None:
    """Posts an issue-level comment. For inline review comments, use post_pr_review_comment."""
    owner, repo, number = _parse_pr_url(pr_url)
    payload: dict[str, Any] = {"body": body}
    async with _client() as client:
        resp = await client.post(
            f"/repos/{owner}/{repo}/issues/{number}/comments",
            json=payload,
        )
        await _check(resp)


@forge_tool(
    risk="high",
    description=(
        "Commit a patch to the PR's feature branch via the GitHub Contents API. "
        "Requires CommitSafetyGuard clearance before invocation."
    ),
    category="action",
)
async def commit_patch(pr_url: str, patch: Patch) -> CommitMetadata:
    """
    Applies a Patch by updating the file content on the remote branch.
    The patch.diff must be a complete unified diff; this tool reconstructs
    the file content by applying the diff to the current file.
    Requires GITHUB_TOKEN with repo write access.
    """
    import difflib

    owner, repo, number = _parse_pr_url(pr_url)
    async with _client() as client:
        # Get PR metadata to find branch and head SHA
        pr_resp = await client.get(f"/repos/{owner}/{repo}/pulls/{number}")
        pr_data = await _check(pr_resp)
        branch = pr_data["head"]["ref"]

        # Fetch current file content
        file_resp = await client.get(
            f"/repos/{owner}/{repo}/contents/{patch.file}",
            params={"ref": branch},
        )
        file_data = await _check(file_resp)
        current_sha = file_data["sha"]
        current_content = base64.b64decode(
            file_data["content"].replace("\n", "")
        ).decode("utf-8", errors="replace")

        # Apply the unified diff to produce new content
        new_content = _apply_unified_diff(current_content, patch.diff)

        # Commit the new content
        encoded = base64.b64encode(new_content.encode("utf-8")).decode("ascii")
        commit_resp = await client.put(
            f"/repos/{owner}/{repo}/contents/{patch.file}",
            json={
                "message": f"forge: apply patch to {patch.file}",
                "content": encoded,
                "sha": current_sha,
                "branch": branch,
            },
        )
        commit_data = await _check(commit_resp)

    commit_info = commit_data["commit"]
    return CommitMetadata(
        sha=commit_info["sha"],
        branch=branch,
        author=commit_info["committer"]["name"],
        timestamp=_parse_datetime(commit_info["committer"]["date"]),
        message=commit_info["message"],
    )


def _apply_unified_diff(original: str, diff: str) -> str:
    """Apply a unified diff to a string, returning the patched content."""
    orig_lines = original.splitlines(keepends=True)
    patch_lines = diff.splitlines(keepends=True)
    result = list(difflib.restore(patch_lines, 2))
    if not result:
        # If restore returns empty, attempt line-by-line application
        return _apply_diff_hunks(orig_lines, patch_lines)
    return "".join(result)


def _apply_diff_hunks(orig_lines: list[str], patch_lines: list[str]) -> str:
    """Minimal unified diff applier for the fallback path."""
    import re as _re

    result = list(orig_lines)
    offset = 0
    hunk_header = _re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")

    i = 0
    while i < len(patch_lines):
        m = hunk_header.match(patch_lines[i])
        if m:
            orig_start = int(m.group(1)) - 1  # convert to 0-indexed
            i += 1
            pos = orig_start + offset
            while i < len(patch_lines) and not hunk_header.match(patch_lines[i]):
                line = patch_lines[i]
                if line.startswith("-"):
                    if pos < len(result):
                        result.pop(pos)
                        offset -= 1
                elif line.startswith("+"):
                    result.insert(pos, line[1:])
                    pos += 1
                    offset += 1
                else:
                    pos += 1
                i += 1
        else:
            i += 1

    return "".join(result)
