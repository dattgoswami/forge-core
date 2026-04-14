"""Finding, FindingSet — structured code-review and analysis output."""
from __future__ import annotations

from enum import Enum
from typing import List

from pydantic import BaseModel, Field


class Severity(str, Enum):
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    INFO = "info"


class Category(str, Enum):
    BUG = "bug"
    SECURITY = "security"
    PERFORMANCE = "performance"
    STYLE = "style"


class Finding(BaseModel):
    id: str = Field(description="Unique identifier for this finding.")
    severity: Severity
    category: Category
    file: str = Field(description="Relative file path within the repo.")
    line_range: tuple[int, int] = Field(description="(start, end) line numbers, inclusive.")
    description: str = Field(description="Human-readable description of the issue.")
    suggested_fix_hint: str | None = Field(
        default=None,
        description="Optional hint for how to fix this finding.",
    )

    def is_actionable(self) -> bool:
        return self.severity in (Severity.HIGH, Severity.MEDIUM)


class FindingSet(BaseModel):
    findings: List[Finding] = Field(default_factory=list)

    def actionable(self) -> list[Finding]:
        """Return only HIGH and MEDIUM severity findings."""
        return [f for f in self.findings if f.is_actionable()]

    def by_severity(self, severity: Severity) -> list[Finding]:
        return [f for f in self.findings if f.severity == severity]

    def by_category(self, category: Category) -> list[Finding]:
        return [f for f in self.findings if f.category == category]

    def by_file(self, file: str) -> list[Finding]:
        return [f for f in self.findings if f.file == file]

    @property
    def total(self) -> int:
        return len(self.findings)

    @property
    def high_count(self) -> int:
        return sum(1 for f in self.findings if f.severity == Severity.HIGH)

    @property
    def medium_count(self) -> int:
        return sum(1 for f in self.findings if f.severity == Severity.MEDIUM)
