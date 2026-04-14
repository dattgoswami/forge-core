"""PIIGuard — scans generated output for personally-identifiable and credential data."""
from __future__ import annotations

import re
from dataclasses import dataclass

from forge_core.guardrails import GuardResult, GuardViolation


@dataclass(frozen=True)
class PIIMatch:
    kind: str
    value: str
    start: int
    end: int


# ---------------------------------------------------------------------------
# PII patterns
# Keys are human-readable PII category names returned in violation messages.
# ---------------------------------------------------------------------------

_PII_PATTERNS: dict[str, re.Pattern[str]] = {
    "us_ssn": re.compile(r"\b\d{3}-\d{2}-\d{4}\b"),
    "credit_card": re.compile(r"\b(?:\d{4}[\s\-]){3}\d{4}\b"),
    "email_address": re.compile(
        r"\b[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}\b"
    ),
    "us_phone": re.compile(
        r"\b(?:\+?1[\s\-.]?)?\(?\d{3}\)?[\s\-.]?\d{3}[\s\-.]?\d{4}\b"
    ),
    "aws_access_key": re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    "private_key_header": re.compile(
        r"-----BEGIN\s+(?:RSA\s+|EC\s+|DSA\s+|OPENSSH\s+)?PRIVATE\s+KEY-----"
    ),
    "github_token": re.compile(
        r"\b(?:ghp_[a-zA-Z0-9]{36}|github_pat_[a-zA-Z0-9_]{82}|ghs_[a-zA-Z0-9]{36})\b"
    ),
    "generic_api_key": re.compile(
        # High-entropy 32–64 char hex strings often used as API keys
        r"\b[a-f0-9]{32,64}\b",
    ),
    "jwt_token": re.compile(
        r"\beyJ[a-zA-Z0-9\-_]+\.[a-zA-Z0-9\-_]+\.[a-zA-Z0-9\-_]+\b"
    ),
}


class PIIGuard:
    """
    Scans text (e.g. PR body, agent-generated output, code comments) for PII
    and credential patterns before the text is posted externally.

    By default all patterns are active. Pass `disabled_kinds` to skip specific
    categories (e.g. `disabled_kinds={"email_address"}` for codebases where
    email addresses in comments are expected).
    """

    def __init__(
        self,
        disabled_kinds: set[str] | None = None,
        extra_patterns: dict[str, re.Pattern[str]] | None = None,
    ) -> None:
        self._patterns = dict(_PII_PATTERNS)
        if extra_patterns:
            self._patterns.update(extra_patterns)
        self._disabled = disabled_kinds or set()

    def scan(self, text: str) -> list[PIIMatch]:
        """Return all PII matches found in text (does not raise)."""
        matches: list[PIIMatch] = []
        for kind, pattern in self._patterns.items():
            if kind in self._disabled:
                continue
            for m in pattern.finditer(text):
                # Skip generic_api_key matches that are common code artifacts
                if kind == "generic_api_key" and _is_likely_hash(m.group()):
                    continue
                matches.append(PIIMatch(kind=kind, value=m.group(), start=m.start(), end=m.end()))
        return matches

    def check(self, text: str) -> GuardResult:
        """Raise GuardViolation if any PII is found in text."""
        matches = self.scan(text)
        if matches:
            kinds = ", ".join(sorted({m.kind for m in matches}))
            raise GuardViolation(
                guard="PIIGuard",
                reason=f"Output contains {len(matches)} potential PII/credential match(es): [{kinds}]. Review before posting.",
                subject=text[:200],
            )
        return GuardResult(passed=True)


def _is_likely_hash(value: str) -> bool:
    """Heuristic: hex strings that are SHA-1/SHA-256 commit hashes are not PII."""
    if len(value) in (40, 64):  # SHA-1 or SHA-256
        return True
    return False
