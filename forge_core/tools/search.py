"""Search tools — code search, symbol lookup, and repo map construction."""
from __future__ import annotations

import ast
import asyncio
import os
import re
from pathlib import Path

from forge_core.schemas.repo import FileNode, RepoMap, SearchResult, SymbolKind, SymbolRef
from forge_core.tools.registry import forge_tool

# ---------------------------------------------------------------------------
# Language detection helpers
# ---------------------------------------------------------------------------

_EXT_TO_LANG: dict[str, str] = {
    ".py": "python",
    ".js": "javascript",
    ".ts": "typescript",
    ".tsx": "typescript",
    ".jsx": "javascript",
    ".rs": "rust",
    ".go": "go",
    ".java": "java",
    ".rb": "ruby",
    ".sh": "shell",
    ".md": "markdown",
    ".toml": "toml",
    ".yaml": "yaml",
    ".yml": "yaml",
    ".json": "json",
    ".html": "html",
    ".css": "css",
    ".c": "c",
    ".cpp": "cpp",
    ".h": "c",
    ".hpp": "cpp",
}


def _detect_language(path: str) -> str | None:
    return _EXT_TO_LANG.get(Path(path).suffix.lower())


# ---------------------------------------------------------------------------
# Tools
# ---------------------------------------------------------------------------


@forge_tool(
    risk="low",
    description="Search for a regex pattern across code files in a directory.",
    category="search",
)
async def search_code(
    directory: str,
    query: str,
    file_pattern: str = "*.py",
    context_lines: int = 2,
    max_results: int = 200,
) -> list[SearchResult]:
    """
    Grep-like search. `query` is a Python regex pattern.
    Returns up to `max_results` matches with surrounding context.
    """

    def _search() -> list[SearchResult]:
        pattern = re.compile(query)
        root = Path(directory)
        results: list[SearchResult] = []

        for p in root.rglob(file_pattern):
            if not p.is_file():
                continue
            try:
                lines = p.read_text(encoding="utf-8", errors="replace").splitlines()
            except OSError:
                continue

            rel = str(p.relative_to(root))
            for idx, line in enumerate(lines):
                if pattern.search(line):
                    before = lines[max(0, idx - context_lines) : idx]
                    after = lines[idx + 1 : idx + 1 + context_lines]
                    results.append(
                        SearchResult(
                            file=rel,
                            line=idx + 1,
                            line_content=line.strip(),
                            context_before=before,
                            context_after=after,
                        )
                    )
                    if len(results) >= max_results:
                        return results
        return results

    return await asyncio.to_thread(_search)


@forge_tool(
    risk="low",
    description="Find where a named symbol (function, class, method) is defined.",
    category="search",
)
async def find_symbol(directory: str, name: str) -> list[SymbolRef]:
    """
    Parses Python AST for all .py files under `directory` and returns
    SymbolRef objects for any top-level or class-level definition matching `name`.
    """

    def _find() -> list[SymbolRef]:
        root = Path(directory)
        results: list[SymbolRef] = []

        for p in root.rglob("*.py"):
            if not p.is_file():
                continue
            try:
                source = p.read_text(encoding="utf-8", errors="replace")
                tree = ast.parse(source, filename=str(p))
            except (OSError, SyntaxError):
                continue

            rel = str(p.relative_to(root))
            for node in ast.walk(tree):
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == name:
                    results.append(
                        SymbolRef(
                            name=node.name,
                            kind=SymbolKind.FUNCTION,
                            file=rel,
                            line=node.lineno,
                            end_line=node.end_lineno,
                            docstring=ast.get_docstring(node),
                        )
                    )
                elif isinstance(node, ast.ClassDef) and node.name == name:
                    results.append(
                        SymbolRef(
                            name=node.name,
                            kind=SymbolKind.CLASS,
                            file=rel,
                            line=node.lineno,
                            end_line=node.end_lineno,
                            docstring=ast.get_docstring(node),
                        )
                    )
        return results

    return await asyncio.to_thread(_find)


@forge_tool(
    risk="low",
    description="Build a structural map of the repository (files + Python symbols).",
    category="search",
)
async def build_repo_map(directory: str, max_depth: int = 10) -> RepoMap:
    """
    Walks `directory` up to `max_depth` levels deep, collects all files,
    and parses Python symbols for .py files.
    """

    def _build() -> RepoMap:
        root = Path(directory).resolve()
        file_nodes: list[FileNode] = []

        for dirpath, dirnames, filenames in os.walk(root):
            # Prune depth
            rel_dir = Path(dirpath).relative_to(root)
            if len(rel_dir.parts) >= max_depth:
                dirnames.clear()
                continue
            # Skip hidden dirs and common noise dirs
            dirnames[:] = [
                d for d in dirnames
                if not d.startswith(".") and d not in {"__pycache__", "node_modules", ".git", ".venv", "venv"}
            ]

            for fname in filenames:
                fp = Path(dirpath) / fname
                if not fp.is_file():
                    continue
                rel = str(fp.relative_to(root))
                lang = _detect_language(rel)

                try:
                    stat = fp.stat()
                    size = stat.st_size
                    mtime = stat.st_mtime
                except OSError:
                    size = 0
                    mtime = None

                symbols: list[SymbolRef] = []
                if lang == "python":
                    symbols = _extract_python_symbols(fp, rel)

                file_nodes.append(
                    FileNode(
                        path=rel,
                        language=lang,
                        size_bytes=size,
                        last_modified=mtime,
                        symbols=symbols,
                    )
                )

        return RepoMap(root=str(root), files=sorted(file_nodes, key=lambda f: f.path))

    return await asyncio.to_thread(_build)


def _extract_python_symbols(fp: Path, rel: str) -> list[SymbolRef]:
    """Parse a Python file and extract top-level and class-level symbols."""
    try:
        source = fp.read_text(encoding="utf-8", errors="replace")
        tree = ast.parse(source, filename=str(fp))
    except (OSError, SyntaxError):
        return []

    symbols: list[SymbolRef] = []
    for node in ast.iter_child_nodes(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            symbols.append(
                SymbolRef(
                    name=node.name,
                    kind=SymbolKind.FUNCTION,
                    file=rel,
                    line=node.lineno,
                    end_line=node.end_lineno,
                    docstring=ast.get_docstring(node),
                )
            )
        elif isinstance(node, ast.ClassDef):
            symbols.append(
                SymbolRef(
                    name=node.name,
                    kind=SymbolKind.CLASS,
                    file=rel,
                    line=node.lineno,
                    end_line=node.end_lineno,
                    docstring=ast.get_docstring(node),
                )
            )
            for child in ast.iter_child_nodes(node):
                if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    symbols.append(
                        SymbolRef(
                            name=child.name,
                            kind=SymbolKind.METHOD,
                            file=rel,
                            line=child.lineno,
                            end_line=child.end_lineno,
                        )
                    )
        elif isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name):
                    symbols.append(
                        SymbolRef(
                            name=target.id,
                            kind=SymbolKind.VARIABLE,
                            file=rel,
                            line=node.lineno,
                        )
                    )
    return symbols
