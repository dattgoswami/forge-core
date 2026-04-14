"""ImplementationPlan, AtomicTask — inter-agent contract for the planning stage."""
from __future__ import annotations

from enum import Enum
from typing import List

from pydantic import BaseModel, Field


class RiskLevel(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class AtomicTask(BaseModel):
    file_path: str = Field(description="Relative path of the file this task modifies.")
    instruction: str = Field(description="Precise instruction for the Coder agent on this file.")
    expected_diff_size: int = Field(
        description="Estimated lines changed; used by ScopeGuard budget enforcement.",
        ge=1,
    )
    test_implications: str = Field(
        description="Which existing tests are affected, or which new tests must be added.",
    )


class ImplementationPlan(BaseModel):
    tasks: List[AtomicTask] = Field(description="Ordered list of atomic coding tasks.")
    risk_level: RiskLevel
    rationale: str = Field(description="Why this approach was chosen; referenced in PR body.")
    estimated_token_cost: int | None = Field(
        default=None,
        description="Estimated total token cost for the full implementation run.",
    )

    def high_risk(self) -> bool:
        return self.risk_level == RiskLevel.HIGH

    @property
    def total_expected_diff_lines(self) -> int:
        return sum(t.expected_diff_size for t in self.tasks)

    @property
    def affected_files(self) -> list[str]:
        return [t.file_path for t in self.tasks]
