"""Tests for forge_core.schemas.findings."""
import pytest
from pydantic import ValidationError

from forge_core.schemas.findings import Category, Finding, FindingSet, Severity


def _finding(id: str = "F001", severity: Severity = Severity.HIGH) -> Finding:
    return Finding(
        id=id,
        severity=severity,
        category=Category.BUG,
        file="src/foo.py",
        line_range=(10, 15),
        description="Null dereference on line 12.",
        suggested_fix_hint="Add None check before access.",
    )


class TestFinding:
    def test_basic_construction(self) -> None:
        f = _finding()
        assert f.id == "F001"
        assert f.severity == Severity.HIGH
        assert f.is_actionable()

    def test_is_actionable_high(self) -> None:
        assert _finding(severity=Severity.HIGH).is_actionable()

    def test_is_actionable_medium(self) -> None:
        assert _finding(severity=Severity.MEDIUM).is_actionable()

    def test_not_actionable_low(self) -> None:
        assert not _finding(severity=Severity.LOW).is_actionable()

    def test_not_actionable_info(self) -> None:
        assert not _finding(severity=Severity.INFO).is_actionable()

    def test_optional_fix_hint_none(self) -> None:
        f = Finding(
            id="F002",
            severity=Severity.LOW,
            category=Category.STYLE,
            file="a.py",
            line_range=(1, 1),
            description="Style issue.",
        )
        assert f.suggested_fix_hint is None

    def test_invalid_severity_raises(self) -> None:
        with pytest.raises(ValidationError):
            Finding(
                id="X",
                severity="critical",  # type: ignore[arg-type]
                category=Category.BUG,
                file="x.py",
                line_range=(1, 1),
                description="...",
            )

    def test_serialization_round_trip(self) -> None:
        f = _finding()
        assert Finding.model_validate(f.model_dump()) == f


class TestFindingSet:
    def test_empty(self) -> None:
        fs = FindingSet()
        assert fs.total == 0
        assert fs.actionable() == []

    def test_actionable_filters(self) -> None:
        fs = FindingSet(
            findings=[
                _finding("F1", Severity.HIGH),
                _finding("F2", Severity.MEDIUM),
                _finding("F3", Severity.LOW),
                _finding("F4", Severity.INFO),
            ]
        )
        actionable = fs.actionable()
        assert len(actionable) == 2
        assert {f.id for f in actionable} == {"F1", "F2"}

    def test_by_severity(self) -> None:
        fs = FindingSet(
            findings=[_finding("A", Severity.HIGH), _finding("B", Severity.LOW)]
        )
        assert len(fs.by_severity(Severity.HIGH)) == 1
        assert len(fs.by_severity(Severity.LOW)) == 1

    def test_by_category(self) -> None:
        f1 = _finding("A")
        f2 = Finding(
            id="B", severity=Severity.LOW, category=Category.SECURITY,
            file="x.py", line_range=(1, 1), description="sec"
        )
        fs = FindingSet(findings=[f1, f2])
        assert len(fs.by_category(Category.BUG)) == 1
        assert len(fs.by_category(Category.SECURITY)) == 1

    def test_by_file(self) -> None:
        fs = FindingSet(
            findings=[
                _finding("A"),
                Finding(id="B", severity=Severity.LOW, category=Category.STYLE,
                        file="other.py", line_range=(1, 1), description="x"),
            ]
        )
        assert len(fs.by_file("src/foo.py")) == 1
        assert len(fs.by_file("other.py")) == 1

    def test_high_medium_counts(self) -> None:
        fs = FindingSet(
            findings=[
                _finding("A", Severity.HIGH),
                _finding("B", Severity.HIGH),
                _finding("C", Severity.MEDIUM),
            ]
        )
        assert fs.high_count == 2
        assert fs.medium_count == 1
