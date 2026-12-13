"""Pre-LLM PII detection, redaction, and safe masked previews."""

from __future__ import annotations

import re
from dataclasses import dataclass

# Ordered from most specific to more general to prevent partial overlaps.
PII_PATTERNS: tuple[tuple[str, re.Pattern[str], str], ...] = (
    (
        "API_KEY",
        re.compile(
            r"\b(?:sk-[A-Za-z0-9_-]{12,}|ghp_[A-Za-z0-9]{20,}|AKIA[0-9A-Z]{16}|AIza[0-9A-Za-z_-]{20,})\b"
        ),
        "[REDACTED_API_KEY]",
    ),
    (
        "EMAIL",
        re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"),
        "[REDACTED_EMAIL]",
    ),
    (
        "SSN",
        re.compile(r"(?<!\d)\d{3}-\d{2}-\d{4}(?!\d)"),
        "[REDACTED_SSN]",
    ),
    (
        "CREDIT_CARD",
        re.compile(r"(?<!\d)(?:\d{4}[-\s]?){3}\d{4}(?!\d)"),
        "[REDACTED_CARD]",
    ),
    (
        "ID",
        re.compile(r"(?<!\d)(?:\d{12}|\d{4}[-\s]\d{4}[-\s]\d{4})(?!\d)"),
        "[REDACTED_ID]",
    ),
    (
        "PHONE",
        re.compile(
            r"(?<!\d)(?:\+\d{1,3}[-.\s]?)?(?:\(\d{3}\)|\d{3})[-.\s]?\d{3}[-.\s]?\d{4}(?!\d)"
        ),
        "[REDACTED_PHONE]",
    ),
)


@dataclass(frozen=True)
class LeakFinding:
    """Sanitized record of a redacted PII entity (never stores raw secret)."""

    pii_type: str
    preview: str
    placeholder: str


def _mask_secret(raw: str, pii_type: str) -> str:
    """Create a short, non-sensitive preview for dashboard visibility."""
    if pii_type == "EMAIL" and "@" in raw:
        local, domain = raw.split("@", 1)
        head = local[:2] if len(local) > 2 else local[:1]
        return f"{head}***@{domain}"
    if len(raw) <= 4:
        return "***"
    return f"{raw[:2]}***{raw[-2:]}"


def redact_pii(text: str) -> tuple[str, list[LeakFinding]]:
    """Redact PII in text and return (cleaned_text, sanitized_findings)."""
    cleaned = text
    findings: list[LeakFinding] = []

    for pii_type, pattern, placeholder in PII_PATTERNS:
        matches: list[str] = []

        def _replace(match: re.Match[str]) -> str:
            matches.append(match.group(0))
            return placeholder

        cleaned = pattern.sub(_replace, cleaned)
        for raw in matches:
            findings.append(
                LeakFinding(
                    pii_type=pii_type,
                    preview=_mask_secret(raw, pii_type),
                    placeholder=placeholder,
                )
            )

    return cleaned, findings
