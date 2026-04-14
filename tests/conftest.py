"""Shared fixtures for the forge-core test suite."""
from __future__ import annotations

import pytest

from forge_core.schemas.plan import AtomicTask, ImplementationPlan, RiskLevel
from forge_core.schemas.pr import Patch


# ---------------------------------------------------------------------------
# Schema fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def safe_patch() -> Patch:
    """A patch that passes all guardrails."""
    return Patch(
        file="src/utils.py",
        diff="@@ -1,3 +1,4 @@\n context\n-old line\n+new line\n context",
        confidence=0.90,
        is_safe_to_autocommit=True,
    )


@pytest.fixture
def low_confidence_patch() -> Patch:
    return Patch(
        file="src/utils.py",
        diff="@@ -1,2 +1,2 @@\n context\n-old\n+new",
        confidence=0.50,
        is_safe_to_autocommit=True,
    )


@pytest.fixture
def blocked_path_patch() -> Patch:
    return Patch(
        file="auth/login.py",
        diff="@@ -1,2 +1,2 @@\n ctx\n-old\n+new",
        confidence=0.95,
        is_safe_to_autocommit=True,
    )


@pytest.fixture
def unsafe_flag_patch() -> Patch:
    return Patch(
        file="src/utils.py",
        diff="@@ -1,2 +1,2 @@\n ctx\n-old\n+new",
        confidence=0.90,
        is_safe_to_autocommit=False,
    )


@pytest.fixture
def implementation_plan() -> ImplementationPlan:
    return ImplementationPlan(
        tasks=[
            AtomicTask(
                file_path="src/utils.py",
                instruction="Add null check before calling process()",
                expected_diff_size=5,
                test_implications="tests/test_utils.py::test_null_input must pass",
            ),
        ],
        risk_level=RiskLevel.LOW,
        rationale="Defensive null check to prevent AttributeError on None input.",
        estimated_token_cost=1500,
    )


@pytest.fixture
def tmp_workspace(tmp_path):
    """A temporary directory that acts as a fake workspace root."""
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "utils.py").write_text("def helper():\n    pass\n", encoding="utf-8")
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_utils.py").write_text(
        "def test_placeholder():\n    assert True\n", encoding="utf-8"
    )
    return tmp_path
