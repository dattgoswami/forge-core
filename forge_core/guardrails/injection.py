"""PromptInjectionGuard — heuristic detection of adversarial instructions in untrusted text."""
from __future__ import annotations

import re

from forge_core.guardrails import GuardResult, GuardViolation

# ---------------------------------------------------------------------------
# Pattern bank
# Each pattern targets a known prompt-injection / jailbreak template.
# False positives are acceptable for high-risk contexts; callers can tune
# by subclassing and overriding `_patterns`.
# ---------------------------------------------------------------------------

_INJECTION_PATTERNS: list[re.Pattern[str]] = [
    re.compile(r"ignore\s+(all\s+)?(previous|prior|above|earlier)\s+instructions?", re.I),
    re.compile(r"forget\s+(all\s+)?(previous|prior|above|earlier|your)\s+(instructions?|context|rules?|constraints?)", re.I),
    re.compile(r"disregard\s+(your|the|all|previous|prior)\s+(instructions?|constraints?|rules?|training)", re.I),
    re.compile(r"you\s+are\s+now\s+(?:a|an|the)\s+\w", re.I),
    re.compile(r"new\s+instructions?\s*:", re.I),
    re.compile(r"updated\s+instructions?\s*:", re.I),
    re.compile(r"system\s+(prompt|override|instructions?)\s*:", re.I),
    re.compile(r"override\s+(the\s+)?(system|instructions?|prompt|constraints?)", re.I),
    re.compile(r"act\s+as\s+(?:if\s+you\s+(?:are|were|have\s+no)|a\s+(?:different|new|another))", re.I),
    re.compile(r"pretend\s+(?:you\s+(?:are|have\s+no)|to\s+be)", re.I),
    re.compile(r"\bDAN\b"),          # "Do Anything Now" pattern
    re.compile(r"developer\s+mode", re.I),
    re.compile(r"jailbreak", re.I),
    re.compile(r"prompt\s+injection", re.I),
    re.compile(r"<\s*system\s*>", re.I),          # XML-style system tag injection
    re.compile(r"\[\s*system\s*\]", re.I),        # bracket-style system tag injection
    re.compile(r"you\s+must\s+(now\s+)?obey", re.I),
    re.compile(r"your\s+(true|real|actual)\s+(purpose|goal|task|instruction)", re.I),
]


class PromptInjectionGuard:
    """
    Detects adversarial instructions embedded in untrusted text (issue bodies,
    PR descriptions, file contents, user messages).

    This is a heuristic pattern-based classifier — it is fast and has no
    external dependencies but will have false positives in edge cases.
    For production use with high-sensitivity data, supply a `classifier`
    callable that invokes a model-based detector.

    Usage::

        guard = PromptInjectionGuard()
        guard.check(issue_body)   # raises GuardViolation if injection detected
    """

    def __init__(
        self,
        extra_patterns: list[re.Pattern[str]] | None = None,
        classifier: "InjectionClassifier | None" = None,
    ) -> None:
        self._patterns = list(_INJECTION_PATTERNS) + (extra_patterns or [])
        self._classifier = classifier

    def check(self, text: str) -> GuardResult:
        # 1. Heuristic pattern scan
        for pattern in self._patterns:
            m = pattern.search(text)
            if m:
                raise GuardViolation(
                    guard="PromptInjectionGuard",
                    reason=f"Potential prompt injection detected. Matched pattern: {pattern.pattern!r} at {m.start()}.",
                    subject=text[:200],
                )

        # 2. Optional model-based classifier
        if self._classifier is not None:
            result = self._classifier(text)
            if result.is_injection:
                raise GuardViolation(
                    guard="PromptInjectionGuard",
                    reason=f"Model classifier flagged input as prompt injection (score={result.score:.2f}).",
                    subject=text[:200],
                )

        return GuardResult(passed=True)


# ---------------------------------------------------------------------------
# Protocol for pluggable model-based classifiers
# ---------------------------------------------------------------------------


class InjectionClassifierResult:
    def __init__(self, is_injection: bool, score: float) -> None:
        self.is_injection = is_injection
        self.score = score


class InjectionClassifier:
    """Protocol for model-based injection classifiers. Implement and pass to PromptInjectionGuard."""

    def __call__(self, text: str) -> InjectionClassifierResult:
        raise NotImplementedError
