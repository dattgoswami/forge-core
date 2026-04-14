"""Tests for forge_core.tools.filesystem."""
import pytest

from forge_core.tools.filesystem import (
    _apply_unified_diff_python,
    apply_diff,
    get_file_diff,
    list_files,
    read_file,
    write_file,
)


class TestReadFile:
    async def test_read_existing_file(self, tmp_workspace) -> None:
        content = await read_file(str(tmp_workspace / "src" / "utils.py"))
        assert "def helper" in content

    async def test_read_missing_file_raises(self, tmp_path) -> None:
        with pytest.raises(FileNotFoundError):
            await read_file(str(tmp_path / "nonexistent.py"))


class TestWriteFile:
    async def test_write_and_read_back(self, tmp_path) -> None:
        target = str(tmp_path / "out.py")
        await write_file(target, "print('hello')\n")
        content = await read_file(target)
        assert content == "print('hello')\n"

    async def test_creates_parent_directories(self, tmp_path) -> None:
        target = str(tmp_path / "a" / "b" / "c.txt")
        await write_file(target, "data")
        assert (tmp_path / "a" / "b" / "c.txt").exists()

    async def test_overwrite_existing(self, tmp_path) -> None:
        target = tmp_path / "f.py"
        target.write_text("old")
        await write_file(str(target), "new")
        assert target.read_text() == "new"


class TestListFiles:
    async def test_lists_python_files(self, tmp_workspace) -> None:
        files = await list_files(str(tmp_workspace), "*.py")
        py_files = [f for f in files if f.endswith(".py")]
        assert len(py_files) >= 2

    async def test_lists_all_files_default_pattern(self, tmp_workspace) -> None:
        files = await list_files(str(tmp_workspace))
        assert len(files) >= 2

    async def test_empty_directory(self, tmp_path) -> None:
        files = await list_files(str(tmp_path))
        assert files == []

    async def test_returns_sorted(self, tmp_workspace) -> None:
        files = await list_files(str(tmp_workspace))
        assert files == sorted(files)


class TestGetFileDiff:
    async def test_generates_unified_diff(self) -> None:
        original = "line1\nline2\nline3\n"
        modified = "line1\nline2_modified\nline3\n"
        diff = await get_file_diff(original, modified, "test.py")
        assert "line2" in diff
        assert "-line2" in diff
        assert "+line2_modified" in diff

    async def test_identical_files_empty_diff(self) -> None:
        content = "same\n"
        diff = await get_file_diff(content, content, "a.py")
        assert diff == ""

    async def test_diff_has_file_headers(self) -> None:
        diff = await get_file_diff("old\n", "new\n", "myfile.py")
        assert "a/myfile.py" in diff
        assert "b/myfile.py" in diff


class TestApplyUnifiedDiffPython:
    def test_add_line(self) -> None:
        original = "line1\nline2\nline3\n"
        diff = (
            "--- a/file\n"
            "+++ b/file\n"
            "@@ -1,3 +1,4 @@\n"
            " line1\n"
            " line2\n"
            "+inserted\n"
            " line3\n"
        )
        result = _apply_unified_diff_python(original, diff)
        assert "inserted" in result
        assert "line1" in result
        assert "line3" in result

    def test_remove_line(self) -> None:
        original = "keep\nremove\nkeep2\n"
        diff = (
            "--- a/file\n"
            "+++ b/file\n"
            "@@ -1,3 +1,2 @@\n"
            " keep\n"
            "-remove\n"
            " keep2\n"
        )
        result = _apply_unified_diff_python(original, diff)
        assert "remove" not in result
        assert "keep" in result
        assert "keep2" in result

    def test_replace_line(self) -> None:
        original = "a\nb\nc\n"
        diff = (
            "--- a/file\n"
            "+++ b/file\n"
            "@@ -1,3 +1,3 @@\n"
            " a\n"
            "-b\n"
            "+B\n"
            " c\n"
        )
        result = _apply_unified_diff_python(original, diff)
        assert "B\n" in result
        assert "b\n" not in result


class TestApplyDiff:
    async def test_apply_to_real_file(self, tmp_path) -> None:
        target = tmp_path / "f.py"
        target.write_text("a = 1\nb = 2\n")
        diff = (
            "--- a/f.py\n"
            "+++ b/f.py\n"
            "@@ -1,2 +1,2 @@\n"
            " a = 1\n"
            "-b = 2\n"
            "+b = 3\n"
        )
        await apply_diff(str(target), diff)
        content = target.read_text()
        assert "b = 3" in content
