"""RepoMap, FileNode, SymbolRef — structural representation of a repository."""
from __future__ import annotations

from enum import Enum
from typing import List

from pydantic import BaseModel, Field


class SymbolKind(str, Enum):
    FUNCTION = "function"
    CLASS = "class"
    METHOD = "method"
    VARIABLE = "variable"
    IMPORT = "import"
    CONSTANT = "constant"


class SymbolRef(BaseModel):
    name: str
    kind: SymbolKind
    file: str = Field(description="Relative file path within the repo.")
    line: int = Field(ge=1, description="Line where the symbol is defined.")
    end_line: int | None = Field(default=None, description="Last line of the symbol, if known.")
    docstring: str | None = None


class SearchResult(BaseModel):
    """A single grep-like code search hit."""

    file: str = Field(description="Relative file path.")
    line: int = Field(ge=1)
    line_content: str = Field(description="The matching line content (stripped).")
    context_before: List[str] = Field(
        default_factory=list,
        description="Up to 2 lines before the match.",
    )
    context_after: List[str] = Field(
        default_factory=list,
        description="Up to 2 lines after the match.",
    )


class FileNode(BaseModel):
    path: str = Field(description="Relative file path within the repo root.")
    language: str | None = Field(default=None, description="Detected programming language.")
    size_bytes: int = Field(default=0, ge=0)
    last_modified: float | None = Field(default=None, description="Unix timestamp of last modification.")
    symbols: List[SymbolRef] = Field(default_factory=list)


class RepoMap(BaseModel):
    """Structural map of an entire repository."""

    root: str = Field(description="Absolute path to the repository root.")
    files: List[FileNode] = Field(default_factory=list)

    def by_language(self, language: str) -> list[FileNode]:
        return [f for f in self.files if f.language == language]

    def find_symbol(self, name: str) -> list[SymbolRef]:
        results: list[SymbolRef] = []
        for node in self.files:
            results.extend(s for s in node.symbols if s.name == name)
        return results

    def find_symbols_by_kind(self, kind: SymbolKind) -> list[SymbolRef]:
        results: list[SymbolRef] = []
        for node in self.files:
            results.extend(s for s in node.symbols if s.kind == kind)
        return results

    @property
    def total_files(self) -> int:
        return len(self.files)

    @property
    def total_size_bytes(self) -> int:
        return sum(f.size_bytes for f in self.files)

    @property
    def languages(self) -> set[str]:
        return {f.language for f in self.files if f.language is not None}
