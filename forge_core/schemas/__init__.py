"""forge_core.schemas — Pydantic v2 inter-agent contracts.

All agents in all frameworks produce and consume these types.
Schema fields are additive-only between minor versions; removals are major version changes.
"""
from forge_core.schemas.findings import Category, Finding, FindingSet, Severity
from forge_core.schemas.plan import AtomicTask, ImplementationPlan, RiskLevel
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
from forge_core.schemas.repo import FileNode, RepoMap, SearchResult, SymbolKind, SymbolRef
from forge_core.schemas.verification import (
    LinterResult,
    TestResult,
    TestStatus,
    TypeCheckResult,
    VerificationReport,
)

__all__ = [
    # findings
    "Category",
    "Finding",
    "FindingSet",
    "Severity",
    # plan
    "AtomicTask",
    "ImplementationPlan",
    "RiskLevel",
    # pr
    "CommitMetadata",
    "FileDiff",
    "Patch",
    "PRComment",
    "PRDiff",
    "PRDraft",
    "PRMetadata",
    "RepoFile",
    # repo
    "FileNode",
    "RepoMap",
    "SearchResult",
    "SymbolKind",
    "SymbolRef",
    # verification
    "LinterResult",
    "TestResult",
    "TestStatus",
    "TypeCheckResult",
    "VerificationReport",
]
