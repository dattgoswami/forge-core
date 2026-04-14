"""Tests for forge_core.tools.github — uses httpx mocking via respx."""
import pytest

from forge_core.tools.github import (
    GitHubAPIError,
    _apply_diff_hunks,
    _apply_unified_diff,
    _parse_pr_url,
    _parse_repo_url,
)


class TestParseUrls:
    def test_parse_pr_url(self) -> None:
        owner, repo, num = _parse_pr_url("https://github.com/django/django/pull/123")
        assert owner == "django"
        assert repo == "django"
        assert num == 123

    def test_parse_pr_url_trailing_slash(self) -> None:
        owner, repo, num = _parse_pr_url("https://github.com/org/myrepo/pull/99/")
        assert owner == "org"
        assert repo == "myrepo"
        assert num == 99

    def test_parse_pr_url_invalid_raises(self) -> None:
        with pytest.raises(ValueError, match="Not a valid GitHub PR URL"):
            _parse_pr_url("https://github.com/org/repo/issues/42")

    def test_parse_repo_url(self) -> None:
        owner, repo = _parse_repo_url("https://github.com/python/cpython")
        assert owner == "python"
        assert repo == "cpython"

    def test_parse_repo_url_invalid_raises(self) -> None:
        with pytest.raises(ValueError, match="Not a valid GitHub repo URL"):
            _parse_repo_url("not-a-url")


class TestApplyUnifiedDiff:
    def test_returns_string(self) -> None:
        original = "line1\nline2\n"
        diff = (
            "--- a/file\n+++ b/file\n"
            "@@ -1,2 +1,2 @@\n"
            " line1\n"
            "-line2\n"
            "+line2_new\n"
        )
        result = _apply_unified_diff(original, diff)
        assert isinstance(result, str)

    def test_empty_diff_returns_via_restore_or_fallback(self) -> None:
        original = "hello\n"
        # An empty diff should not crash
        result = _apply_unified_diff(original, "")
        assert isinstance(result, str)


class TestApplyDiffHunks:
    def test_add_line(self) -> None:
        orig = ["a\n", "b\n", "c\n"]
        patch = [
            "@@ -1,3 +1,4 @@\n",
            " a\n",
            "+new\n",
            " b\n",
            " c\n",
        ]
        result = _apply_diff_hunks(orig, patch)
        assert "new\n" in result
        assert "a\n" in result

    def test_remove_line(self) -> None:
        orig = ["a\n", "b\n", "c\n"]
        patch = [
            "@@ -1,3 +1,2 @@\n",
            " a\n",
            "-b\n",
            " c\n",
        ]
        result = _apply_diff_hunks(orig, patch)
        assert "b\n" not in result
        assert "a\n" in result
        assert "c\n" in result


class TestGitHubAPIError:
    def test_message_format(self) -> None:
        err = GitHubAPIError(404, "Not Found")
        assert "404" in str(err)
        assert "Not Found" in str(err)
        assert err.status_code == 404
