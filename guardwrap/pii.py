"""Pre-LLM sensitive data detection, Luhn-verified card redaction, and safe previews."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Callable, Mapping

_SECRET_KV_RE = re.compile(
    r"(?i)(\b(?:password|passwd|pwd|secret|api_key|apikey|access_token|auth_token)\s*[:=]\s*[\"']?)([^\s\"',;]{4,})([\"']?)"
)


def _luhn_valid(digits: str) -> bool:
    """Validate credit/debit card numbers using the Luhn checksum."""
    if not (13 <= len(digits) <= 19) or not digits.isdigit():
        return False
    # Reject trivial all-same-digit sequences like 0000000000000000
    if len(set(digits)) == 1:
        return False
    total = 0
    for idx, ch in enumerate(reversed(digits)):
        n = int(ch)
        if idx % 2 == 1:
            n *= 2
            if n > 9:
                n -= 9
        total += n
    return total % 10 == 0


@dataclass(frozen=True)
class _Rule:
    pii_type: str
    pattern: re.Pattern[str]
    placeholder: str
    validator: Callable[[str], bool] | None = None


# Ordered from most specific to more general to prevent partial/wrong matches.
PII_RULES: tuple[_Rule, ...] = (
    _Rule(
        "PRIVATE_KEY",
        re.compile(
            r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----[\s\S]*?-----END [A-Z0-9 ]*PRIVATE KEY-----"
        ),
        "[REDACTED_PRIVATE_KEY]",
    ),
    _Rule(
        "DB_URI",
        re.compile(
            r"(?:postgres(?:ql)?|mysql|mongodb(?:\+srv)?|redis|amqp)://[^\s:@]+:[^\s@]+@[^\s]+"
        ),
        "[REDACTED_DB_URI]",
    ),
    _Rule(
        "JWT",
        re.compile(r"\beyJ[A-Za-z0-9_-]{8,}\.eyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\b"),
        "[REDACTED_JWT]",
    ),
    _Rule(
        "API_KEY",
        re.compile(
            r"\b(?:"
            r"gsk_[A-Za-z0-9_-]{16,}"
            r"|sk-[A-Za-z0-9_-]{12,}"
            r"|(?:pk|rk)_(?:live|test)_[A-Za-z0-9]{16,}"
            r"|gh[pousr]_[A-Za-z0-9]{20,}"
            r"|github_pat_[A-Za-z0-9_]{20,}"
            r"|AKIA[0-9A-Z]{16}"
            r"|AIza[0-9A-Za-z_-]{20,}"
            r"|xox[baprs]-[A-Za-z0-9-]{10,}"
            r"|hf_[A-Za-z0-9]{20,}"
            r"|Bearer\s+[A-Za-z0-9._~+/=-]{12,}"
            r")\b"
        ),
        "[REDACTED_API_KEY]",
    ),
    _Rule(
        "EMAIL",
        re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"),
        "[REDACTED_EMAIL]",
    ),
    _Rule(
        "CREDIT_CARD",
        re.compile(r"(?<!\d)(?:\d[ -]?){12,18}\d(?!\d)"),
        "[REDACTED_CARD]",
        validator=lambda raw: _luhn_valid(re.sub(r"\D", "", raw)),
    ),
    _Rule(
        "SSN",
        re.compile(r"(?<!\d)\d{3}-\d{2}-\d{4}(?!\d)"),
        "[REDACTED_SSN]",
    ),
    _Rule(
        "PAN",
        re.compile(r"\b[A-Z]{5}[0-9]{4}[A-Z]\b"),
        "[REDACTED_PAN]",
    ),
    _Rule(
        "ID",
        re.compile(r"(?<![\d-])(?:\d{12}|\d{4}[-\s]\d{4}[-\s]\d{4})(?![\d-])"),
        "[REDACTED_ID]",
    ),
    _Rule(
        "PHONE",
        re.compile(
            r"(?<![\d-])(?:"
            r"\+\d{1,3}[-.\s]?\d{5}[-.\s]?\d{5}"
            r"|(?:\+\d{1,3}[-.\s]?)?(?:\(\d{3}\)|\d{3})[-.\s]?\d{3}[-.\s]?\d{4}"
            r")(?![\d-])"
        ),
        "[REDACTED_PHONE]",
    ),
    _Rule(
        "IP_ADDRESS",
        re.compile(
            r"\b(?:(?:25[0-5]|2[0-4]\d|1?\d\d?)\.){3}(?:25[0-5]|2[0-4]\d|1?\d\d?)\b"
        ),
        "[REDACTED_IP]",
    ),
)


@dataclass(frozen=True)
class LeakFinding:
    """Sanitized record of a redacted entity (never stores the raw secret)."""

    pii_type: str
    preview: str
    placeholder: str


def _mask_secret(raw: str, pii_type: str) -> str:
    """Create a short, non-sensitive preview for audit visibility."""
    if pii_type == "EMAIL" and "@" in raw:
        local, domain = raw.split("@", 1)
        head = local[:2] if len(local) > 2 else local[:1]
        return f"{head}***@{domain}"
    if pii_type == "CREDIT_CARD":
        digits = re.sub(r"\D", "", raw)
        return f"****-****-****-{digits[-4:]}" if len(digits) >= 4 else "****"
    if len(raw) <= 6:
        return "***"
    return f"{raw[:2]}***{raw[-2:]}"


def redact_pii(
    text: str,
    extra_patterns: Mapping[str, str | re.Pattern[str]] | None = None,
) -> tuple[str, list[LeakFinding]]:
    """Redact sensitive data in text and return (cleaned_text, sanitized_findings)."""
    cleaned = text
    findings: list[LeakFinding] = []

    # 1. Inline key=value secrets (preserve key label, mask only value)
    def _replace_secret_kv(match: re.Match[str]) -> str:
        prefix, secret_val, suffix = match.group(1), match.group(2), match.group(3)
        findings.append(
            LeakFinding(
                pii_type="SECRET",
                preview=_mask_secret(secret_val, "SECRET"),
                placeholder="[REDACTED_SECRET]",
            )
        )
        return f"{prefix}[REDACTED_SECRET]{suffix}"

    cleaned = _SECRET_KV_RE.sub(_replace_secret_kv, cleaned)

    # 2. Built-in ordered rules
    for rule in PII_RULES:
        def _replace(match: re.Match[str], r: _Rule = rule) -> str:
            raw = match.group(0)
            if r.validator is not None and not r.validator(raw):
                return raw
            findings.append(
                LeakFinding(
                    pii_type=r.pii_type,
                    preview=_mask_secret(raw, r.pii_type),
                    placeholder=r.placeholder,
                )
            )
            return r.placeholder

        cleaned = rule.pattern.sub(_replace, cleaned)

    # 3. Optional caller-provided patterns
    if extra_patterns:
        for label, pat in extra_patterns.items():
            compiled = re.compile(pat) if isinstance(pat, str) else pat
            pii_type = label.upper()
            placeholder = f"[REDACTED_{pii_type}]"

            def _replace_custom(
                match: re.Match[str], p_type: str = pii_type, ph: str = placeholder
            ) -> str:
                raw = match.group(0)
                findings.append(
                    LeakFinding(
                        pii_type=p_type,
                        preview=_mask_secret(raw, p_type),
                        placeholder=ph,
                    )
                )
                return ph

            cleaned = compiled.sub(_replace_custom, cleaned)

    return cleaned, findings
