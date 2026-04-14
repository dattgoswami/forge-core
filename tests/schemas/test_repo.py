"""Tests for forge_core.schemas.repo."""
from forge_core.schemas.repo import FileNode, RepoMap, SearchResult, SymbolKind, SymbolRef


def _sym(name: str, kind: SymbolKind = SymbolKind.FUNCTION, file: str = "a.py") -> SymbolRef:
    return SymbolRef(name=name, kind=kind, file=file, line=1)


class TestSymbolRef:
    def test_construction(self) -> None:
        s = _sym("my_func")
        assert s.name == "my_func"
        assert s.kind == SymbolKind.FUNCTION

    def test_optional_fields(self) -> None:
        s = _sym("Foo", SymbolKind.CLASS)
        assert s.end_line is None
        assert s.docstring is None


class TestFileNode:
    def test_defaults(self) -> None:
        node = FileNode(path="src/main.py")
        assert node.language is None
        assert node.size_bytes == 0
        assert node.symbols == []


class TestRepoMap:
    def _map(self) -> RepoMap:
        return RepoMap(
            root="/repo",
            files=[
                FileNode(
                    path="a.py",
                    language="python",
                    size_bytes=100,
                    symbols=[_sym("func_a", SymbolKind.FUNCTION, "a.py")],
                ),
                FileNode(
                    path="b.ts",
                    language="typescript",
                    size_bytes=200,
                ),
                FileNode(
                    path="c.py",
                    language="python",
                    size_bytes=50,
                    symbols=[
                        _sym("ClassB", SymbolKind.CLASS, "c.py"),
                        _sym("func_a", SymbolKind.FUNCTION, "c.py"),
                    ],
                ),
            ],
        )

    def test_total_files(self) -> None:
        m = self._map()
        assert m.total_files == 3

    def test_total_size(self) -> None:
        m = self._map()
        assert m.total_size_bytes == 350

    def test_by_language(self) -> None:
        m = self._map()
        assert len(m.by_language("python")) == 2
        assert len(m.by_language("typescript")) == 1
        assert len(m.by_language("go")) == 0

    def test_find_symbol_all_occurrences(self) -> None:
        m = self._map()
        results = m.find_symbol("func_a")
        assert len(results) == 2  # in a.py and c.py

    def test_find_symbol_not_found(self) -> None:
        m = self._map()
        assert m.find_symbol("nonexistent") == []

    def test_find_symbols_by_kind(self) -> None:
        m = self._map()
        classes = m.find_symbols_by_kind(SymbolKind.CLASS)
        assert len(classes) == 1
        assert classes[0].name == "ClassB"

    def test_languages_set(self) -> None:
        m = self._map()
        assert m.languages == {"python", "typescript"}


class TestSearchResult:
    def test_construction(self) -> None:
        r = SearchResult(
            file="src/a.py",
            line=42,
            line_content="    def foo():",
            context_before=["# comment"],
            context_after=["    pass"],
        )
        assert r.line == 42
        assert r.file == "src/a.py"

    def test_defaults(self) -> None:
        r = SearchResult(file="x.py", line=1, line_content="x = 1")
        assert r.context_before == []
        assert r.context_after == []
