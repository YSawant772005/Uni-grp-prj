"""Conservative, audited batch approval of source-supported, descriptive facts.

All reviewable facts can be *assessed* through a stable cursor. Only facts whose
specific values appear in authoritative source excerpts are auto-approved.
Other facts are intentionally left in their original state for human review.
"""
from __future__ import annotations

import json
import re
import uuid
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from urllib.parse import urlsplit

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import ApiError
from app.models import FactEvidence, FactRecord, FactReviewEvent, FactVersion, Source, SourceDocument, User
from app.services import admin

# These fields have no derived financial, admissions, identity or publication
# projection in services/fact_projection.py. Changes to that service should be
# considered before extending this allowlist.
SAFE_DESCRIPTIVE_KEYS = frozenset({
    "degree_level_as_reported", "academic_mention_as_reported",
    "discipline_area", "academic_field_as_reported",
    "study_mode_as_reported", "teaching_language_as_reported",
    "language_of_instruction_as_reported", "course_credits_as_reported",
    "duration_as_reported", "degree_award_as_reported",
    "academic_area_as_reported", "degree_type_as_reported",
    "qualification_as_reported", "specialization_as_reported",
})
REVIEWABLE = ("candidate", "in_review", "conflicted", "stale")
AUTO_STATUSES = ("candidate", "in_review")
SOURCE_TYPES = frozenset({"official_university", "government", "regulator"})
PERMITTED_POLICIES = frozenset({"permitted_fetch", "licensed_api", "public_dataset"})
POLICY_VERSION = "official-evidence-descriptive-v1"


def _normalized(value: str) -> str:
    return " ".join(re.findall(r"\w+", value.casefold(), flags=re.UNICODE))


def _claims(value: object) -> list[str]:
    """Extract meaningful values, never trust status/confidence metadata alone."""
    candidates: list[str] = []
    if isinstance(value, dict):
        for item in value.values():
            candidates.extend(_claims(item))
    elif isinstance(value, list):
        for item in value:
            candidates.extend(_claims(item))
    elif isinstance(value, str):
        normalized = _normalized(value)
        if len(normalized) >= 7 and len(normalized) <= 160 and len(normalized.split()) >= 2:
            candidates.append(normalized)
    return candidates[:12]


def _host(url: str | None) -> str:
    try:
        parts = urlsplit(url or "")
        return (parts.hostname or "").lower() if parts.scheme == "https" else ""
    except ValueError:
        return ""


def evidence_decision(fact: FactRecord, version: FactVersion | None,
                      evidence_rows: list[tuple[FactEvidence, SourceDocument, Source]],
                      now: datetime | None = None) -> tuple[bool, str]:
    """Deny by default. Traceability alone is not proof of a fact value."""
    if str(fact.current_status) not in AUTO_STATUSES:
        return False, "not_auto_approvable_status"
    if fact.fact_key not in SAFE_DESCRIPTIVE_KEYS:
        return False, "manual_review_required_for_fact_type"
    if version is None or str(version.status) == "verified":
        return False, "missing_or_approved_version"
    if not version or not isinstance(version.value_json, dict) or not version.value_json:
        return False, "missing_structured_value"
    claims = _claims(version.value_json)
    if not claims:
        return False, "value_not_safe_for_text_matching"
    if any(str(e.supports_or_conflicts) == "conflicts" for e, _, _ in evidence_rows):
        return False, "conflicting_evidence"
    if not evidence_rows:
        return False, "missing_evidence"
    now = now or datetime.now(timezone.utc)
    for e, document, source in evidence_rows:
        if str(e.supports_or_conflicts) != "supports":
            continue
        if not source.enabled or str(source.source_type) not in SOURCE_TYPES:
            continue
        if str(source.allowed_use_policy) not in PERMITTED_POLICIES or source.authority_tier > 2:
            continue
        if str(document.fetch_status) != "fetched" or document.http_status != 200:
            continue
        host, source_host = _host(document.canonical_url), _host(source.base_url)
        if not host or not source_host or not (host == source_host or host.endswith("." + source_host)):
            continue
        retrieved = document.retrieved_at
        if retrieved is None:
            continue
        age = now - (retrieved.replace(tzinfo=timezone.utc) if retrieved.tzinfo is None else retrieved)
        if age > timedelta(days=365) or age < -timedelta(days=1):
            continue
        # A content hash/URL alone is not sufficient. Demand the fact's actual
        # value appears in a source-specific excerpt, not merely a huge dataset.
        excerpt = e.evidence_excerpt or ""
        if not excerpt.strip() or len(excerpt) > 4000:
            continue
        normalized_excerpt = _normalized(excerpt)
        if any(claim in normalized_excerpt for claim in claims):
            return True, "value_matches_authoritative_source_excerpt"
    return False, "authoritative_value_match_missing"


def run_page(db: Session, user: User, *, cursor: uuid.UUID | None = None,
             limit: int = 100, dry_run: bool = True,
             request_id: str | None = None) -> dict:
    """Advance through *all* reviewable IDs, no offset skipping on status change.

    Transaction and audit commits are handled by FastAPI get_db; the CLI may
    explicitly commit each page. A per-record savepoint isolates failures.
    """
    if not 1 <= limit <= 100:
        raise ValueError("limit must be between 1 and 100")
    query = select(FactRecord.id).where(FactRecord.current_status.in_(REVIEWABLE))
    if cursor:
        query = query.where(FactRecord.id > cursor)
    ids = list(db.scalars(query.order_by(FactRecord.id).limit(limit + 1)).all())
    has_more = len(ids) > limit
    ids = ids[:limit]
    if not ids:
        return {"checked": 0, "eligible": 0, "approved": 0, "skipped": 0,
                "reasons": {}, "next_cursor": None, "has_more": False, "dry_run": dry_run}

    rows = db.execute(
        select(FactEvidence, SourceDocument, Source)
        .join(SourceDocument, FactEvidence.source_document_id == SourceDocument.id)
        .join(Source, SourceDocument.source_id == Source.id)
        .join(FactVersion, FactEvidence.fact_version_id == FactVersion.id)
        .join(FactRecord, FactVersion.id == FactRecord.current_version_id)
        .where(FactRecord.id.in_(ids))
    ).all()
    by_version: dict[uuid.UUID, list] = defaultdict(list)
    for evidence, doc, source in rows:
        by_version[evidence.fact_version_id].append((evidence, doc, source))
    version_ids = list(db.scalars(select(FactRecord.current_version_id).where(FactRecord.id.in_(ids))).all())
    versions = db.scalars(select(FactVersion).where(FactVersion.id.in_([v for v in version_ids if v]))).all()
    version_by_id = {version.id: version for version in versions}
    facts = {fact.id: fact for fact in db.scalars(select(FactRecord).where(FactRecord.id.in_(ids))).all()}
    eligible = approved = 0
    reasons: Counter[str] = Counter()
    for fact_id in ids:
        fact = facts[fact_id]
        current_version = version_by_id.get(fact.current_version_id)
        ok, reason = evidence_decision(fact, current_version, by_version.get(fact.current_version_id, []))
        if not ok:
            reasons[reason] += 1
            continue
        eligible += 1
        if dry_run:
            reasons["eligible_preview"] += 1
            continue
        try:
            with db.begin_nested():
                locked = admin._locked_fact(db, fact_id)
                # Re-fetch under lock so a concurrent human action wins safely.
                db.refresh(locked)
                live_version = db.get(FactVersion, locked.current_version_id) if locked.current_version_id else None
                still_ok, reason2 = evidence_decision(locked, live_version, by_version.get(locked.current_version_id, []))
                if not still_ok or locked.current_version_id != current_version.id:
                    reasons["changed_during_review"] += 1
                    continue
                from app.services.fact_projection import apply_reviewed_fact
                projection = apply_reviewed_fact(db, locked, live_version)
                if projection != "evidence_only":
                    raise ValueError("Automatic approval cannot mutate projected university or programme data")
                before = {"current_status": str(locked.current_status), "version_status": str(live_version.status)}
                now = datetime.now(timezone.utc)
                why = f"Automated approval ({POLICY_VERSION}): official source excerpt matches the stored descriptive value; initiated by administrator."
                live_version.status = "verified"
                live_version.reviewed_by_user_id = user.id
                live_version.reviewed_at = now
                live_version.review_reason = why
                locked.current_status = "verified"
                db.add(FactReviewEvent(fact_record_id=locked.id, fact_version_id=live_version.id,
                                       reviewer_user_id=user.id, action="auto_approve", reason=why))
                admin._audit(db, user, "fact_auto_approved", locked.id, request_id, why, before,
                             {"current_status": "verified", "version_status": "verified", "policy": POLICY_VERSION})
                db.flush()
            approved += 1
        except Exception:
            reasons["processing_error_needs_manual_review"] += 1
            # The failed savepoint is rolled back; other facts continue.
    return {"checked": len(ids), "eligible": eligible, "approved": approved,
            "skipped": len(ids) - (approved if not dry_run else eligible),
            "reasons": dict(reasons), "next_cursor": str(ids[-1]) if has_more else None,
            "has_more": has_more, "dry_run": dry_run,
            "note": "All reviewable records are evaluated. Only matching authoritative descriptive facts are auto-approved. No programme is published."}


def propose_correction(db: Session, user: User, fact_id: uuid.UUID, *,
                       value: dict, reason: str, expected_version_id: uuid.UUID) -> dict:
    if not isinstance(value, dict) or not value:
        raise ApiError(422, "INVALID_VALUE", "A nonempty JSON object is required.")
    if len(json.dumps(value, ensure_ascii=False)) > 20000:
        raise ApiError(422, "INVALID_VALUE", "The edited JSON value is too large.")
    if len(reason.strip()) < 15:
        raise ApiError(422, "INVALID_REASON", "Explain the correction in at least 15 characters.")
    fact = admin._locked_fact(db, fact_id)
    if fact.current_version_id != expected_version_id:
        raise ApiError(409, "CONFLICT", "The current version changed. Reload before editing.")
    previous = db.get(FactVersion, expected_version_id)
    if previous is None:
        raise ApiError(409, "CONFLICT", "This fact has no current version.")
    latest = db.scalar(select(FactVersion.version_number).where(FactVersion.fact_record_id == fact.id)
                       .order_by(FactVersion.version_number.desc()).limit(1)) or 0
    proposed = FactVersion(fact_record_id=fact.id, version_number=latest + 1,
                           value_json=value, normalized_value_json=None, status="candidate",
                           extraction_method="manual_correction", created_by_user_id=user.id,
                           effective_from=previous.effective_from, effective_to=previous.effective_to,
                           applicable_intake_year=previous.applicable_intake_year,
                           applicable_intake_term=previous.applicable_intake_term)
    db.add(proposed)
    db.flush()
    why = reason.strip()
    db.add(FactReviewEvent(fact_record_id=fact.id, fact_version_id=proposed.id,
                           reviewer_user_id=user.id, action="correction_proposed", reason=why))
    admin._audit(db, user, "fact_correction_proposed", fact.id, None, why,
                 {"current_version_id": str(expected_version_id)},
                 {"proposed_version_id": str(proposed.id), "current_version_unchanged": True})
    db.flush()
    return {"fact_id": str(fact.id), "proposed_version_id": str(proposed.id),
            "current_version_id": str(fact.current_version_id),
            "message": "Correction saved as a separate candidate version. Current published value is unchanged until review."}
