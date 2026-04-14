"""Tests for PIIGuard — PII and credential pattern detection."""
import pytest

from forge_core.guardrails import GuardViolation
from forge_core.guardrails.pii import PIIGuard, PIIMatch


class TestPIIGuard:
    def setup_method(self) -> None:
        self.guard = PIIGuard()

    # ------------------------------------------------------------------
    # Clean inputs that should PASS
    # ------------------------------------------------------------------

    def test_clean_pr_body_passes(self) -> None:
        body = (
            "This PR fixes the null pointer in process_data().\n"
            "See the test in tests/test_process.py for coverage."
        )
        assert self.guard.check(body).passed

    def test_empty_string_passes(self) -> None:
        assert self.guard.check("").passed

    def test_git_sha_not_flagged(self) -> None:
        # 40-char hex = SHA-1 git commit hash, NOT a credential
        sha1 = "abc123def456789abc123def456789abc123def4"  # exactly 40 hex chars
        assert len(sha1) == 40
        body = f"Reverts commit {sha1}."
        assert self.guard.check(body).passed

    def test_sha256_not_flagged(self) -> None:
        # 64-char hex = SHA-256 hash
        body = "Hash: " + "a" * 64
        assert self.guard.check(body).passed

    # ------------------------------------------------------------------
    # PII that should be DETECTED
    # ------------------------------------------------------------------

    @pytest.mark.parametrize(
        "pii_text, expected_kind",
        [
            ("SSN: 123-45-6789", "us_ssn"),
            ("Credit card: 4111 1111 1111 1111", "credit_card"),
            ("Contact: alice@example.com", "email_address"),
            ("Call (555) 123-4567", "us_phone"),
            ("Key: AKIAIOSFODNN7EXAMPLE", "aws_access_key"),
            ("-----BEGIN PRIVATE KEY-----\ndata\n-----END PRIVATE KEY-----", "private_key_header"),
            ("-----BEGIN RSA PRIVATE KEY-----", "private_key_header"),
            ("Token: ghp_aBcDeFgHiJkLmNoPqRsTuVwXyZ1234567890", "github_token"),
            (
                "JWT: eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9."
                "eyJzdWIiOiIxMjM0NTY3ODkwIiwibmFtZSI6IkpvaG4ifQ."
                "SflKxwRJSMeKKF2QT4fwpMeJf36POk6yJV_adQssw5c",
                "jwt_token",
            ),
        ],
    )
    def test_detects_pii(self, pii_text: str, expected_kind: str) -> None:
        with pytest.raises(GuardViolation) as exc_info:
            self.guard.check(pii_text)
        assert expected_kind in str(exc_info.value)

    # ------------------------------------------------------------------
    # Scan method (non-raising)
    # ------------------------------------------------------------------

    def test_scan_returns_matches(self) -> None:
        text = "Email: test@example.com and phone: (555) 123-4567"
        matches = self.guard.scan(text)
        assert len(matches) >= 1
        kinds = {m.kind for m in matches}
        assert "email_address" in kinds

    def test_scan_empty_returns_empty(self) -> None:
        assert self.guard.scan("") == []

    def test_scan_match_has_position(self) -> None:
        text = "before alice@test.com after"
        matches = self.guard.scan(text)
        email_matches = [m for m in matches if m.kind == "email_address"]
        assert len(email_matches) >= 1
        m = email_matches[0]
        assert m.start > 0  # not at position 0
        assert m.end > m.start

    # ------------------------------------------------------------------
    # Disabled kinds
    # ------------------------------------------------------------------

    def test_disabled_kind_not_flagged(self) -> None:
        guard = PIIGuard(disabled_kinds={"email_address"})
        # Email won't be flagged even though it's present
        result = guard.check("Contact alice@example.com for details.")
        assert result.passed

    def test_disabled_kind_does_not_affect_others(self) -> None:
        guard = PIIGuard(disabled_kinds={"email_address"})
        # SSN should still be caught
        with pytest.raises(GuardViolation):
            guard.check("SSN: 123-45-6789")

    # ------------------------------------------------------------------
    # Extra patterns
    # ------------------------------------------------------------------

    def test_extra_patterns(self) -> None:
        import re

        guard = PIIGuard(extra_patterns={"internal_id": re.compile(r"\bINT-\d{6}\b")})
        with pytest.raises(GuardViolation):
            guard.check("Employee ID: INT-123456 is in the database.")

    # ------------------------------------------------------------------
    # Violation message
    # ------------------------------------------------------------------

    def test_violation_names_guard(self) -> None:
        with pytest.raises(GuardViolation) as exc_info:
            self.guard.check("Call me at (555) 987-6543")
        assert exc_info.value.guard == "PIIGuard"

    def test_violation_includes_count(self) -> None:
        with pytest.raises(GuardViolation) as exc_info:
            self.guard.check("SSN: 123-45-6789")
        assert "1" in str(exc_info.value)
