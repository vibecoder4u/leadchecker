"""CSV ingestion and explainable analysis pipeline for LeadChecker's MVP.

This module deliberately uses only the Python standard library. It does not
contact leads, infer consent, or treat public prospects as interested enquiries.
"""
from __future__ import annotations

import csv
import io
import re
from collections import Counter
from typing import Any

from .industries import get_playbook
from .scoring import score_lead

MAX_CSV_BYTES = 1_000_000
MAX_ROWS = 1_000
ALLOWED_CONSENT = {"granted", "denied", "unknown"}
WON_STAGES = {"won", "converted", "customer", "closed won"}


class ImportValidationError(ValueError):
    """Raised when an uploaded CSV cannot safely be processed."""


def _clean(value: Any) -> str:
    return re.sub(r"\s+", " ", str(value or "")).strip()


def _normalize_phone(value: str) -> str:
    value = _clean(value)
    if not value:
        return ""
    digits = re.sub(r"\D", "", value)
    if not digits:
        return ""
    return ("+" if value.startswith("+") else "") + digits


def _normalize_email(value: str) -> str:
    return _clean(value).lower()


def import_csv(csv_text: str, industry: str) -> dict[str, Any]:
    """Validate, normalize and deduplicate a CSV import.

    Required column: full_name. At least one of phone/email is recommended but
    not required; records without either are retained and marked uncontactable.
    """
    if not isinstance(csv_text, str):
        raise ImportValidationError("CSV content must be UTF-8 text.")
    if len(csv_text.encode("utf-8")) > MAX_CSV_BYTES:
        raise ImportValidationError("CSV exceeds the 1 MB import limit.")
    try:
        playbook = get_playbook(industry)
    except KeyError as exc:
        raise ImportValidationError(str(exc)) from exc

    reader = csv.DictReader(io.StringIO(csv_text))
    if not reader.fieldnames:
        raise ImportValidationError("CSV must include a header row.")
    headers = [_clean(h).lower() for h in reader.fieldnames]
    if len(headers) != len(set(headers)):
        raise ImportValidationError("CSV contains duplicate column names.")
    if "full_name" not in headers:
        raise ImportValidationError("CSV must include a full_name column.")

    rows: list[dict[str, Any]] = []
    errors: list[dict[str, Any]] = []
    seen_emails: set[str] = set()
    seen_phones: set[str] = set()
    duplicates = 0

    for line_number, raw in enumerate(reader, start=2):
        if line_number - 1 > MAX_ROWS:
            raise ImportValidationError(f"CSV exceeds the {MAX_ROWS} row limit.")
        row = { _clean(k).lower(): _clean(v) for k, v in raw.items() if k is not None }
        if not any(row.values()):
            continue
        name = row.get("full_name", "")
        if not name:
            errors.append({"row": line_number, "error": "full_name is required"})
            continue

        phone = _normalize_phone(row.get("phone", ""))
        email = _normalize_email(row.get("email", ""))
        if row.get("phone") and len(re.sub(r"\D", "", row["phone"])) < 7:
            errors.append({"row": line_number, "error": "phone must contain at least 7 digits"})
            continue
        if email and not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email):
            errors.append({"row": line_number, "error": "email format is invalid"})
            continue
        if (email and email in seen_emails) or (phone and phone in seen_phones):
            duplicates += 1
            continue

        consent = row.get("consent_status", "unknown").lower()
        if consent not in ALLOWED_CONSENT:
            consent = "unknown"
        row.update({
            "full_name": name,
            "phone": phone,
            "email": email,
            "consent_status": consent,
            "stage": row.get("stage") or playbook["stages"][0],
            "industry": industry.strip().lower(),
            "contactable": bool(phone or email),
        })
        rows.append(row)
        if email:
            seen_emails.add(email)
        if phone:
            seen_phones.add(phone)

    enriched = []
    for row in rows:
        result = score_lead(row).as_dict()
        enriched.append({**row, "score": result["score"], "score_band": result["band"],
                         "score_reasons": result["reasons"]})

    return {
        "industry": industry.strip().lower(),
        "imported": len(enriched),
        "duplicates_skipped": duplicates,
        "invalid_rows": len(errors),
        "errors": errors,
        "leads": enriched,
        "analysis": analyze_leads(enriched),
    }


def analyze_leads(leads: list[dict[str, Any]]) -> dict[str, Any]:
    """Return transparent aggregate metrics from already-normalized lead rows."""
    stages = Counter(_clean(x.get("stage", "Unknown")) or "Unknown" for x in leads)
    sources = Counter(_clean(x.get("source", "Unknown")) or "Unknown" for x in leads)
    bands = Counter(_clean(x.get("score_band", "unscored")) or "unscored" for x in leads)
    total = len(leads)
    won = sum(1 for x in leads if _clean(x.get("stage", "")).lower() in WON_STAGES)
    contactable = sum(1 for x in leads if x.get("contactable") or x.get("phone") or x.get("email"))
    consented = sum(1 for x in leads if x.get("consent_status") == "granted")
    return {
        "total_leads": total,
        "contactable_leads": contactable,
        "uncontactable_leads": total - contactable,
        "consent_granted": consented,
        "consent_not_granted_or_unknown": total - consented,
        "stage_counts": dict(sorted(stages.items())),
        "source_counts": dict(sorted(sources.items())),
        "score_bands": dict(sorted(bands.items())),
        "won_leads": won,
        "lead_to_customer_rate_percent": round((won / total) * 100, 1) if total else 0.0,
        "notes": [
            "A lead score is a prioritization aid, not a conversion probability.",
            "A score never grants communication permission.",
            "Only records explicitly marked consent_status=granted count as consented.",
        ],
    }
