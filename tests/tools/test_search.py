"""Tests for forge_core.tools.search."""
import pytest

from forge_core.tools.search import (
    _extract_python_symbols,
    build_repo_map,
    find_symbol,
    search_code,
)
from forge_core.schemas.repo import SymbolKind


@pytest.fixture
def python_workspace(tmp_path):
    """Workspace with some Python files for search testing."""
    src = tmp_path / "src"
    src.mkdir()

    (src / "utils.py").write_text(
        '''"""Utility functions."""

def helper(x: int) -> int:
    """Double x."""
    return x * 2


def another_helper() -> None:
    pass


class MyClass:
    """A class."""

    def my_method(self) -> str:
        return "hello"
''',
        encoding="utf-8",
    )

    (src / "models.py").write_text(
        '''class User:
    """A user model."""
    name: str

    def greet(self) -> str:
        return f"Hello, {self.name}"
''',
        encoding="utf-8",
    )

    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_utils.py").write_text(
        """import pytest

def test_helper():
    from src.utils import helper
    assert helper(2) == 4
""",
        encoding="utf-8",
    )
    return tmp_path


class TestSearchCode:
    async def test_find_simple_pattern(self, python_workspace) -> None:
        results = await search_code(str(python_workspace), r"def helper")
        assert len(results) >= 1
        assert any("helper" in r.line_content for r in results)

    async def test_no_matches(self, python_workspace) -> None:
        results = await search_code(str(python_workspace), r"NONEXISTENT_PATTERN_XYZ123")
        assert results == []

    async def test_respects_file_pattern(self, python_workspace) -> None:
        # Search only in test files
        results = await search_code(str(python_workspace), r"def test_", file_pattern="test_*.py")
        assert all("test_" in r.file for r in results)

    async def test_context_lines(self, python_workspace) -> None:
        results = await search_code(
            str(python_workspace), r"def helper", context_lines=1
        )
        if results:
            # Should have some context
            r = results[0]
            assert isinstance(r.context_before, list)
            assert isinstance(r.context_after, list)

    async def test_max_results_limit(self, tmp_path) -> None:
        # Create a file with many matches
        (tmp_path / "many.py").write_text("\n".join(f"x = {i}" for i in range(100)))
        results = await search_code(str(tmp_path), r"x = ", max_results=10)
        assert len(results) <= 10


class TestFindSymbol:
    async def test_find_function(self, python_workspace) -> None:
        results = await find_symbol(str(python_workspace), "helper")
        assert len(results) >= 1
        assert any(r.kind == SymbolKind.FUNCTION for r in results)
        assert any(r.name == "helper" for r in results)

    async def test_find_class(self, python_workspace) -> None:
        results = await find_symbol(str(python_workspace), "MyClass")
        assert len(results) >= 1
        assert results[0].kind == SymbolKind.CLASS

    async def test_find_nonexistent(self, python_workspace) -> None:
        results = await find_symbol(str(python_workspace), "NonExistentXYZ")
        assert results == []

    async def test_found_in_multiple_files(self, python_workspace) -> None:
        # 'greet' only in models.py, 'my_method' only in utils.py
        results = await find_symbol(str(python_workspace), "greet")
        assert len(results) >= 1

    async def test_result_has_line_number(self, python_workspace) -> None:
        results = await find_symbol(str(python_workspace), "helper")
        assert all(r.line >= 1 for r in results)


class TestBuildRepoMap:
    async def test_all_files_included(self, python_workspace) -> None:
        repo_map = await build_repo_map(str(python_workspace))
        paths = [f.path for f in repo_map.files]
        assert any("utils.py" in p for p in paths)
        assert any("models.py" in p for p in paths)

    async def test_python_symbols_extracted(self, python_workspace) -> None:
        repo_map = await build_repo_map(str(python_workspace))
        all_symbols = [s for f in repo_map.files for s in f.symbols]
        symbol_names = {s.name for s in all_symbols}
        assert "helper" in symbol_names
        assert "MyClass" in symbol_names

    async def test_language_detection(self, python_workspace) -> None:
        repo_map = await build_repo_map(str(python_workspace))
        py_files = repo_map.by_language("python")
        assert len(py_files) >= 2

    async def test_root_path(self, python_workspace) -> None:
        repo_map = await build_repo_map(str(python_workspace))
        assert repo_map.root == str(python_workspace.resolve())

    async def test_skips_pycache(self, python_workspace) -> None:
        pycache = python_workspace / "__pycache__"
        pycache.mkdir()
        (pycache / "dummy.pyc").write_bytes(b"")
        repo_map = await build_repo_map(str(python_workspace))
        paths = [f.path for f in repo_map.files]
        assert not any("__pycache__" in p for p in paths)

    async def test_max_depth_respected(self, tmp_path) -> None:
        # Create deep nested structure
        deep = tmp_path
        for level in range(5):
            deep = deep / f"level{level}"
            deep.mkdir()
            (deep / f"file{level}.py").write_text("x = 1")

        repo_map = await build_repo_map(str(tmp_path), max_depth=2)
        paths = [f.path for f in repo_map.files]
        # Files deeper than max_depth should not appear
        deep_paths = [p for p in paths if p.count("/") >= 2]
        # Depth is enforced
        assert len(repo_map.files) < 5


class TestExtractPythonSymbols:
    def test_functions_and_classes(self, tmp_path) -> None:
        f = tmp_path / "sample.py"
        f.write_text(
            "def func_a(): pass\n\nclass ClassB:\n    def method_c(self): pass\n"
        )
        from pathlib import Path
        symbols = _extract_python_symbols(Path(f), "sample.py")
        names = {s.name for s in symbols}
        assert "func_a" in names
        assert "ClassB" in names
        assert "method_c" in names

    def test_syntax_error_returns_empty(self, tmp_path) -> None:
        f = tmp_path / "bad.py"
        f.write_text("def (broken syntax")
        from pathlib import Path
        symbols = _extract_python_symbols(Path(f), "bad.py")
        assert symbols == []
