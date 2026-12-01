"""Explicit admin-initiated, conservative, audited automation across four review queues.

This is NOT blanket verification. Each record passes a stronger prerequisite check
before the existing decision service is called, preserving its audit trail and locks.
"""
from __future__ import annotations

import uuid
from collections import Counter
from datetime import datetime, timedelta, timezone
from urllib.parse import urlsplit

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import ApiError
from app.models import (
    FactRecord, InstitutionIdentityReview, InstitutionReview, Program,
    Source, SourceDocument, University, User,
)
from app.services import admin

BATCH_LIMIT = 25
POLICY = 'review-automation-official-evidence-v1'
CATEGORIES = ('identity', 'institution', 'programme', 'fact')
REASON = 'Official source evidence was verified and matched the required university identity or programme records under automation policy ' + POLICY + '. Approval criteria were confirmed by the existing review service.'


def _host(url: str | None) -> str:
    try:
        parsed = urlsplit(url or '')
        host = (parsed.hostname or '').lower().rstrip('.')
        return host.removeprefix('www.') if parsed.scheme == 'https' else ''
    except ValueError:
        return ''


def _safe_identity(db: Session, review: InstitutionIdentityReview) -> tuple[uuid.UUID | None, str]:
    """Only accept a unique authoritative identifier *already accepted* for the target."""
    from app.services.identity_automation import evaluate_review
    result = evaluate_review(db, review)
    if result['outcome'] != 'strong_match' or result['authoritative_identifier_matches'] < 1:
        return None, 'identity_needs_human_review'
    candidate = (review.candidate_payload or {}).get('candidate') or {}
    target_id = uuid.UUID(result['recommended_university_id']) if result['recommended_university_id'] else None
    target = db.get(University, target_id) if target_id else None
    if target is None or (target.external_identifiers or {}).get('demo_fixture'):
        return None, 'no_real_target_institution'
    if str(candidate.get('country_code') or '').casefold() != str(target.country_code).casefold():
        return None, 'country_not_confirmed'
    if str(candidate.get('name') or '').strip().casefold() != str(target.canonical_name).strip().casefold():
        return None, 'university_name_not_exact'
    if not _host(candidate.get('website')) or _host(candidate.get('website')) != _host(target.official_website_url):
        return None, 'official_website_not_confirmed'
    source = db.get(Source, review.source_id)
    document = db.get(SourceDocument, review.source_document_id)
    if source is None or document is None or document.source_id != source.id:
        return None, 'source_document_missing'
    if not source.enabled or source.authority_tier > 2 or str(source.allowed_use_policy) not in ('public_dataset', 'permitted_fetch', 'licensed_api'):
        return None, 'untrusted_source_policy'
    if str(source.source_type) not in ('official_university', 'government', 'regulator'):
        return None, 'source_not_authoritative'
    if str(document.fetch_status) != 'fetched' or document.http_status != 200:
        return None, 'source_fetch_not_successful'
    if not _host(document.canonical_url) or _host(document.canonical_url) != _host(source.base_url):
        # For this automatic operation, don't permit subdomain ambiguity.
        return None, 'source_domain_mismatch'
    retrieved = document.retrieved_at
    if not retrieved:
        return None, 'source_retrieval_date_missing'
    if retrieved.tzinfo is None:
        retrieved = retrieved.replace(tzinfo=timezone.utc)
    age = datetime.now(timezone.utc) - retrieved
    if age < timedelta(days=-1) or age > timedelta(days=365):
        return None, 'stale_source_document'
    return target.id, 'strong_authoritative_match'


def _safe_institution(db: Session, review: InstitutionReview) -> tuple[bool, str]:
    if review.university_id is None or review.status != 'pending':
        return False, 'review_not_pending'
    record = admin.institution_review_detail(db, review.university_id)
    eligibility = record.get('approval_eligibility') or {}
    if not eligibility.get('eligible'):
        return False, 'institution_evidence_blocked'
    if record.get('website_evidence_status') != 'verified':
        return False, 'website_not_verified'
    if not any(f.get('fact_key') == 'official_name' and f.get('status') == 'verified' and f.get('evidence')
               for f in record.get('facts', [])):
        return False, 'official_name_fact_not_verified'
    if not any(c.get('claim_status') == 'accepted' and c.get('scope') == 'institution'
               for c in record.get('identifier_claims', [])):
        return False, 'authoritative_identifier_missing'
    return True, 'eligible_institution_all_checked'


def _safe_programme(db: Session, program: Program) -> tuple[bool, str]:
    if str(program.publication_status) != 'candidate' or not program.is_active:
        return False, 'not_active_candidate'
    # Strictly require *individual official programme page* verification, even when
    # an alternative registry record might permit human-reviewed publication.
    from app.services.program_evidence import official_program_page, official_registry_page
    page = official_program_page(db, program)
    registry = official_registry_page(db, program)
    if page['status'] != 'verified' and registry['status'] != 'verified_government_program_record':
        return False, 'individual_programme_page_or_official_registry_not_verified'
    ok, msg = admin._publication_evidence(db, program)
    if not ok:
        return False, 'publication_rule_blocked'
    return True, 'official_programme_evidence_verified'


def _ids(db: Session, category: str, cursor: uuid.UUID | None, limit: int) -> tuple[list[uuid.UUID], bool]:
    if category == 'identity':
        model, field, states = InstitutionIdentityReview, InstitutionIdentityReview.status, ('pending',)
    elif category == 'institution':
        model, field, states = InstitutionReview, InstitutionReview.status, ('pending',)
    elif category == 'programme':
        model, field, states = Program, Program.publication_status, ('candidate',)
    else:
        model, field, states = FactRecord, FactRecord.current_status, ('candidate', 'in_review', 'conflicted', 'stale')
    query = select(model.id).where(field.in_(states))
    if cursor is not None:
        query = query.where(model.id > cursor)
    found = list(db.scalars(query.order_by(model.id).limit(limit + 1)))
    return found[:limit], len(found) > limit


def run_page(db: Session, user: User, *, category: str, cursor: uuid.UUID | None,
             limit: int, dry_run: bool, request_id: str | None = None) -> dict:
    if category not in CATEGORIES or limit < 1 or limit > BATCH_LIMIT:
        raise ApiError(422, 'INVALID_AUTOMATION_REQUEST', 'Choose a valid review category and a batch of at most 25.')
    if category == 'fact':
        from app.services.auto_approve_facts import run_page as facts_run_page
        result = facts_run_page(db, user, cursor=cursor, limit=limit, dry_run=dry_run, request_id=request_id)
        result['category'] = category
        return result
    ids, has_more = _ids(db, category, cursor, limit)
    reasons: Counter[str] = Counter()
    eligible = approved = 0
    models = {'identity': InstitutionIdentityReview, 'institution': InstitutionReview, 'programme': Program}
    for record_id in ids:
        obj = db.get(models[category], record_id)
        try:
            if category == 'identity':
                target, reason = _safe_identity(db, obj)
                allowed = target is not None
            elif category == 'institution':
                allowed, reason = _safe_institution(db, obj)
            else:
                allowed, reason = _safe_programme(db, obj)
            if not allowed:
                reasons[reason] += 1
                continue
            eligible += 1
            if dry_run:
                reasons['eligible_preview'] += 1
                continue
            with db.begin_nested():
                # Existing approval functions lock and recheck state and eligibility.
                if category == 'identity':
                    admin.decide_identity_review(db, user, record_id, 'approve_link', REASON,
                                                 request_id, university_id=target)
                elif category == 'institution':
                    admin.decide_institution_review(db, user, obj.university_id, 'approve', REASON, request_id)
                else:
                    admin.set_program_publication(db, user, record_id, 'publish', REASON, request_id)
                db.flush()
            approved += 1
        except Exception:
            # Failed record rolls back only its own savepoint (when active), and
            # remains for manual investigation. No bulk status update occurs.
            reasons['needs_manual_review_or_processing_error'] += 1
    return {
        'category': category, 'checked': len(ids), 'eligible': eligible,
        'approved': approved, 'skipped': len(ids) - (eligible if dry_run else approved),
        'reasons': dict(reasons), 'dry_run': dry_run, 'has_more': has_more,
        'next_cursor': str(ids[-1]) if has_more and ids else None,
        'policy': POLICY,
        'note': 'All records are assessed. Only qualifying official-source records are approved; every decision is audited.'
    }
