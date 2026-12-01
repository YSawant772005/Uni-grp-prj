"""Bounded, automatic, source-backed *pre-review* checks.

This module only inspects already collected source documents, fact-review states,
identity approvals and programme publication criteria. It does NOT browse
untrusted URLs, fabricate sources, change fact statuses or publish programmes.

For *collection* of new evidence, the existing /admin/sources/<id>/refresh
endpoint queues approved source adapters subject to policy and rate limits.
"""
from __future__ import annotations

import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import ApiError
from app.models import (
    InstitutionReview,
    Program,
    ProgramEvidenceCheck,
    ProgramIdentifier,
    Source,
    University,
)
from app.services.program_evidence import official_program_page, official_registry_page


def classify_status(*, institution_approved: bool, source_identity: bool,
                    source_page_verified: bool, eligible: bool) -> str:
    """Never represent a machine check as a human-reviewed verification."""
    if eligible:
        return "ready_for_manual_review"
    if not institution_approved or not source_identity:
        return "needs_identity_review"
    if not source_page_verified:
        return "needs_official_page_evidence"
    return "needs_evidence"


def suggested_next_actions(*, program_id: str, university_id: str | None,
                           institution_approved: bool, accepted_identity: bool,
                           website_status: str, page_status: str,
                           registry_status: str, has_candidate_url: bool,
                           eligible: bool, reason: str | None) -> list[dict[str, str]]:
    """Non-mutating remediation links. These do not assert evidence is verified."""
    if eligible:
        return [{"code": "human_publication", "title": "Final manual publication review",
                 "detail": "The evidence gate currently passes. Examine original sources and record a substantive reviewer reason.",
                 "path": "/admin/program-publication"}]
    actions: list[dict[str, str]] = []
    if university_id and not institution_approved:
        actions.append({"code": "institution_review", "title": "Review the institution",
                        "detail": "Approve the canonical university identity using source-backed institution evidence.",
                        "path": f"/admin/institution-reviews/{university_id}"})
    if not accepted_identity:
        actions.append({"code": "programme_identity", "title": "Check programme source identity",
                        "detail": "Confirm that an accepted, source-specific programme identifier belongs to the linked institution.",
                        "path": "/admin/identity-reviews"})
    if website_status != "verified":
        actions.append({"code": "website_evidence", "title": "Review official university website",
                        "detail": "A recorded website is not enough: check its source-backed website fact and approval.",
                        "path": f"/admin/institution-reviews/{university_id}" if university_id else "/admin/institution-reviews"})
    if page_status != "verified" and registry_status != "verified_government_program_record":
        actions.append({"code": "official_page", "title": (
            "Review recorded programme URL" if has_candidate_url else "Collect an official programme page"),
            "detail": ("A URL is recorded, but its exact programme-page fact needs verified source evidence."
                       if has_candidate_url else "No programme page is recorded. Refresh permitted official sources or attach documented, course-specific evidence through the fact-review workflow."),
            "path": "/admin/review" if has_candidate_url else "/admin/sources"})
    if reason and not any(a['code'] == 'publication_gate' for a in actions):
        actions.append({"code": "publication_gate", "title": "Resolve the publication blocker",
                        "detail": reason, "path": "/admin/review"})
    return actions


def _out(row: ProgramEvidenceCheck | None) -> dict | None:
    if row is None:
        return None
    return {
        "id": str(row.id),
        "program_id": str(row.program_id),
        "checked_at": row.checked_at.isoformat() if row.checked_at else None,
        "status": row.status,
        "checks": row.checks,
        "next_actions": (row.checks or {}).get("next_actions", []),
        "blockers": row.blockers,
        "manual_review_required": row.manual_review_required,
    }


def latest_checks(db: Session, program_ids: list[uuid.UUID]) -> dict[uuid.UUID, dict]:
    """Return latest check for each visible card without N+1 SQL queries."""
    if not program_ids:
        return {}
    # id descending resolves ties when two checks have the same checked_at.
    # This query selects by programme, and operates on at most one UI page.
    from sqlalchemy import desc
    rows = db.scalars(select(ProgramEvidenceCheck).where(
        ProgramEvidenceCheck.program_id.in_(program_ids)
    ).order_by(ProgramEvidenceCheck.program_id, desc(ProgramEvidenceCheck.checked_at),
               desc(ProgramEvidenceCheck.id))).all()
    result = {}
    for row in rows:
        if row.program_id not in result:
            result[row.program_id] = _out(row)
    return result


def check_one(db: Session, program_id: uuid.UUID) -> dict:
    """Persist one diagnostic audit snapshot. No external requests or auto-approval."""
    program = db.get(Program, program_id)
    if program is None:
        raise ApiError(404, "NOT_FOUND", "Programme not found.")

    # Reuse EXACTLY the same publication gate as human approval. Never set status.
    from app.services.admin import _publication_evidence, _institution_review_context
    eligible, reason = _publication_evidence(db, program)
    uni = db.get(University, program.university_id)
    institute = db.scalar(select(InstitutionReview).where(
        InstitutionReview.university_id == program.university_id
    ))
    institute_approved = bool(institute and institute.status == 'approved')
    claims = db.scalars(select(ProgramIdentifier).where(
        ProgramIdentifier.program_id == program.id,
        ProgramIdentifier.claim_status == 'accepted'
    )).all()
    page = official_program_page(db, program, university=uni)
    registry = official_registry_page(db, program)
    page_verified = (page['status'] == 'verified' or
                     registry['status'] == 'verified_government_program_record')
    context = _institution_review_context(db, uni)
    next_actions = suggested_next_actions(
        program_id=str(program.id),
        university_id=str(uni.id) if uni else None,
        institution_approved=institute_approved,
        accepted_identity=bool(claims),
        website_status=(context or {}).get('website_evidence_status', 'unavailable'),
        page_status=page['status'],
        registry_status=registry['status'],
        has_candidate_url=bool(page.get('url') or program.official_program_url),
        eligible=bool(eligible), reason=reason,
    )
    checks = {
        "next_actions": next_actions,
        "degree_is_masters": program.degree_level == 'masters',
        "programme_active": bool(program.is_active),
        "not_demo": bool(uni and not (uni.external_identifiers or {}).get('demo_fixture')),
        "institution_approved": institute_approved,
        "institution_website_evidence": (context or {}).get('website_evidence_status', 'unavailable'),
        "accepted_program_identity": bool(claims),
        "official_programme_page": page['status'],
        "official_registry_page": registry['status'],
        "publication_gate_eligible": bool(eligible),
    }
    status = classify_status(
        institution_approved=institute_approved,
        source_identity=bool(claims),
        source_page_verified=page_verified,
        eligible=eligible,
    )
    blockers = [reason] if reason else []
    if not page_verified and page.get('reason') and page['reason'] not in blockers:
        blockers.append(page['reason'])
    row = ProgramEvidenceCheck(program_id=program.id, status=status,
                               checks=checks, blockers=blockers,
                               manual_review_required=True)
    db.add(row)
    db.flush()
    return _out(row)


def check_batch(db: Session, program_ids: list[uuid.UUID]) -> dict:
    """Bounded; callers must authenticate and authorize before invoking."""
    if not 1 <= len(program_ids) <= 20 or len(set(program_ids)) != len(program_ids):
        raise ApiError(422, 'VALIDATION_ERROR', 'Provide 1–20 distinct programme IDs.')
    scanned = [check_one(db, program_id) for program_id in program_ids]
    return {"scanned": len(scanned), "results": scanned,
            "published": 0, "message": "Automated pre-review only; manual approval remains mandatory."}
