"""InfraPulse Policy Auditor — CERT-In AI Security & DPDP Act 2023 Guardrails.

Provides:
  1. Regex-based PII redaction (names, PAN, Aadhaar, phone numbers, bank accounts)
     before any data is sent to an LLM endpoint.
  2. Strict zero-egress network check blocking non-localhost API URLs when
     AIRGAP_MODE=true.
  3. Tamper-evident JSONL audit logging (output/audit_log.jsonl) with SHA-256
     input file hashes, flagged row counts, model identifiers, and hash chaining.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional
from urllib.parse import urlparse

import pandas as pd

DEFAULT_AUDIT_LOG_PATH = Path(__file__).resolve().parent.parent / "output" / "audit_log.jsonl"

# Compiled regex patterns for Indian PII (DPDP Act 2023)
_PAN_RE = re.compile(r"\b[A-Z]{5}[0-9]{4}[A-Z]\b")
_AADHAAR_RE = re.compile(r"\b\d{4}[\s-]?\d{4}[\s-]?\d{4}\b")
_PHONE_RE = re.compile(r"(?<!\d)(?:\+91[\s-]?)?[6-9]\d{9}(?!\d)")
_BANK_ACCT_RE = re.compile(r"\b\d{9,18}\b")
_HONORIFIC_NAME_RE = re.compile(
    r"\b(?:Shri|Smt|Mr|Mrs|Ms|Dr|Prof)\.?\s+[A-Z][a-z]+(?:\s+[A-Z][a-z]+){0,2}\b"
)

_LOCALHOST_HOSTS = {"localhost", "127.0.0.1", "::1"}


def redact_pii(text: str) -> str:
    """Mask Indian PII (PAN, Aadhaar, phone, bank account, titled names) in text."""
    if not text:
        return text
    masked = _PAN_RE.sub("[REDACTED_PAN]", text)
    masked = _AADHAAR_RE.sub("[REDACTED_AADHAAR]", masked)
    masked = _PHONE_RE.sub("[REDACTED_PHONE]", masked)
    masked = _BANK_ACCT_RE.sub("[REDACTED_BANK_ACCT]", masked)
    masked = _HONORIFIC_NAME_RE.sub("[REDACTED_NAME]", masked)
    return masked


def redact_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    """Return a copy of the DataFrame with PII masked in all string/object columns."""
    sanitized = df.copy()
    for col in sanitized.select_dtypes(include=["object", "string"]).columns:
        sanitized[col] = sanitized[col].apply(
            lambda val: redact_pii(str(val)) if pd.notna(val) else val
        )
    return sanitized


def validate_egress_url(base_url: Optional[str] = None) -> None:
    """Enforce zero-egress when AIRGAP_MODE=true; allow localhost or GroqCloud when false."""
    airgap = os.getenv("AIRGAP_MODE", "false").strip().lower() in {"1", "true", "yes"}
    effective_url = (
        base_url
        or os.getenv("LLM_BASE_URL", "")
        or os.getenv("OPENAI_BASE_URL", "")
    ).strip()

    if not airgap:
        return

    if not effective_url:
        raise PermissionError(
            "AIRGAP_MODE=true blocks default external API egress. "
            "Configure a localhost LLM_BASE_URL (e.g., http://localhost:11434/v1) "
            "or unset LLM_API_KEY to use offline deterministic mode."
        )

    parsed = urlparse(effective_url)
    host = (parsed.hostname or "").lower()
    if host not in _LOCALHOST_HOSTS:
        raise PermissionError(
            f"AIRGAP_MODE=true blocked non-localhost API egress to '{host}' ({effective_url})."
        )


def compute_file_sha256(file_path: str | Path) -> str:
    """Compute SHA-256 hex digest of a file."""
    path = Path(file_path)
    if not path.exists():
        return "FILE_NOT_FOUND"
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def append_audit_log(
    input_file: str | Path,
    flagged_count: int,
    model_id: str,
    mode: str,
    log_path: str | Path = DEFAULT_AUDIT_LOG_PATH,
) -> dict:
    """Append a tamper-evident hash-chained record to output/audit_log.jsonl."""
    out_path = Path(log_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    prev_hash = "GENESIS"
    if out_path.exists():
        lines = [ln.strip() for ln in out_path.read_text(encoding="utf-8").splitlines() if ln.strip()]
        if lines:
            try:
                prev_hash = json.loads(lines[-1]).get("entry_hash", "GENESIS")
            except json.JSONDecodeError:
                prev_hash = "GENESIS"

    payload = {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "input_file": str(input_file),
        "input_sha256": compute_file_sha256(input_file),
        "flagged_row_count": int(flagged_count),
        "model_id": model_id,
        "execution_mode": mode,
        "airgap_mode": os.getenv("AIRGAP_MODE", "false").strip().lower() in {"1", "true", "yes"},
        "prev_hash": prev_hash,
    }
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    payload["entry_hash"] = hashlib.sha256(canonical.encode("utf-8")).hexdigest()

    with out_path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(payload) + "\n")

    return payload
