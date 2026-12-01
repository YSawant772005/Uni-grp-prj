"""Read-only, evidence-based identity prechecks for human review.

No writes, no internet requests, no automatic source linking. An accepted
identifier is evidence of a possible match, never a publication decision.
"""
from __future__ import annotations

import uuid
from collections import Counter
from datetime import datetime, timezone
from urllib.parse import urlsplit

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import ApiError
from app.models import InstitutionIdentityReview, InstitutionIdentifier, University, SourceDocument
from app.ingestion.persist import IDENTITY_NAMESPACES
from app.services.archive import record_context


def _domain(url: str | None) -> str | None:
    if not url:
        return None
    try:
        parsed = urlsplit(url if "://" in url else "https://" + url)
        hostname = (parsed.hostname or "").lower().rstrip(".")
        return hostname[4:] if hostname.startswith("www.") else hostname or None
    except ValueError:
        return None


def _normal(value: object) -> str:
    return str(value or "").strip().casefold()


def _source_identity_assessment(*, candidate: dict, review_status: str,
                                suggested: University | None, matched: dict,
                                document: SourceDocument | None) -> dict:
    """Pure classification from DB-provided accepted claims, not a verification decision.

    matched maps UUID -> {'university': University, 'ids': [identifier descriptions]}.
    """
    evidence: list[dict[str, str]] = []
    name = _normal(candidate.get("name"))
    country = _normal(candidate.get("country_code"))
    host = _domain(candidate.get("website"))
    authoritative = [k for k, value in (candidate.get("identifiers") or {}).items()
                     if k.strip().lower() in IDENTITY_NAMESPACES and _normal(value)]
    if authoritative:
        evidence.append({"level": "info", "message":
                         "Authoritative identifier(s) in source: " + ", ".join(sorted(authoritative)) + "."})
    else:
        evidence.append({"level": "warning", "message":
                         "The source has no authoritative institution identifier to compare."})
    if document:
        evidence.append({"level": "info", "message":
                         "Source document recorded (retrieved evidence, not independent approval)."})
    else:
        evidence.append({"level": "warning", "message": "No source document is available."})

    unique_matches = list(matched.values())
    selected = unique_matches[0]["university"] if len(unique_matches) == 1 else None
    if len(unique_matches) > 1:
        evidence.append({"level": "danger", "message":
                         "Conflicting authoritative identifiers point to different institutions."})
        outcome = "conflict"
        selected = None
    elif selected is not None:
        evidence.append({"level": "positive", "message":
                         "Exact identifier match to an existing accepted institution claim: " +
                         ", ".join(matched[str(selected.id)]["ids"]) + "."})
        outcome = "strong_match"
    else:
        selected = suggested
        outcome = "potential_match" if selected else "needs_evidence"
        evidence.append({"level": "warning", "message":
                         "No matching accepted authoritative identifier was found."})

    if selected:
        if (selected.external_identifiers or {}).get("demo_fixture"):
            outcome = "conflict"
            evidence.append({"level": "danger", "message":
                             "Suggested target is a demo fixture and cannot receive a real source identity."})
            selected = None
        else:
            if country and _normal(selected.country_code) != country:
                outcome = "conflict"
                evidence.append({"level": "danger", "message":
                                 "Country mismatch between source and target institution."})
            elif not country:
                evidence.append({"level": "warning", "message": "The source country is missing."})
            else:
                evidence.append({"level": "positive", "message": "Country codes agree."})
            if name and _normal(selected.canonical_name) == name:
                evidence.append({"level": "positive", "message": "University names match exactly."})
            elif name:
                evidence.append({"level": "warning", "message":
                                 "Names differ; check aliases and original source manually."})
            if host and _domain(selected.official_website_url) == host:
                evidence.append({"level": "positive", "message": "Source and target website hosts agree."})
            else:
                evidence.append({"level": "warning", "message":
                                 "Website match is missing or inconclusive."})
            if suggested and matched and str(suggested.id) != str(selected.id):
                outcome = "conflict"
                evidence.append({"level": "danger", "message":
                                 "Stored suggested university differs from the accepted identifier match."})
    elif outcome == "needs_evidence":
        evidence.append({"level": "warning", "message":
                         "Review source registry and collect an authoritative institution identifier."})

    if review_status != "pending":
        outcome = "already_decided"
        evidence.append({"level": "info", "message": "This review already has a recorded decision."})

    return {
        "outcome": outcome,
        "recommended_university_id": str(selected.id) if selected and outcome in ("strong_match", "potential_match") else None,
        "recommended_name": selected.canonical_name if selected and outcome in ("strong_match", "potential_match") else None,
        "authoritative_identifier_matches": sum(len(v["ids"]) for v in unique_matches),
        "evidence": evidence,
        "requires_manual_approval": True,
    }


def evaluate_review(db: Session, review: InstitutionIdentityReview) -> dict:
    if record_context(db, "institution_identity_reviews", review.id):
        return {"review_id": str(review.id), "outcome": "archived", "evidence": [{
            "level": "warning", "message": "Archived review cannot be changed."}],
            "requires_manual_approval": True,
            "recommended_university_id": None, "recommended_name": None,
            "authoritative_identifier_matches": 0}
    candidate = (review.candidate_payload or {}).get("candidate") or {}
    matched: dict = {}
    for namespace, raw in (candidate.get("identifiers") or {}).items():
        namespace = namespace.strip().lower()
        normalized = _normal(raw)
        if namespace not in IDENTITY_NAMESPACES or not normalized:
            continue
        scopes = candidate.get("identifier_scopes") or {}
        scope = scopes.get(namespace, "reporting_unit" if namespace == "ipeds_unitid" else "institution")
        # Campus- and reporting-scope IDs must never be promoted into an
        # institution-level recommendation.
        if scope != "institution":
            continue
        claims = db.scalars(select(InstitutionIdentifier).where(
            InstitutionIdentifier.namespace == namespace,
            InstitutionIdentifier.normalized_value == normalized,
            InstitutionIdentifier.scope == "institution",
            InstitutionIdentifier.claim_status == "accepted")).all()
        for claim in claims:
            info = matched.setdefault(str(claim.university_id), {"university": db.get(University, claim.university_id), "ids": []})
            if info["university"]:
                info["ids"].append(f"{namespace}: {raw}")
    matched = {key: value for key, value in matched.items() if value["university"]}
    suggested = db.get(University, review.suggested_university_id) if review.suggested_university_id else None
    document = db.get(SourceDocument, review.source_document_id)
    result = _source_identity_assessment(candidate=candidate, review_status=review.status,
                                          suggested=suggested, matched=matched, document=document)
    result["review_id"] = str(review.id)
    return result


def assess_reviews(db: Session, ids: list[uuid.UUID]) -> dict:
    unique = list(dict.fromkeys(ids))
    if len(unique) > 25:
        raise ApiError(422, "VALIDATION_ERROR", "A maximum of 25 reviews may be checked at once.")
    results = []
    for review_id in unique:
        review = db.get(InstitutionIdentityReview, review_id)
        if review is None:
            raise ApiError(404, "NOT_FOUND", "Identity review not found.")
        results.append(evaluate_review(db, review))
    return {
        "checked_at": datetime.now(timezone.utc).isoformat(),
        "checked": len(results),
        "counts": dict(Counter(r["outcome"] for r in results)),
        "results": results,
        "note": "Read-only evidence assessment; no links or decisions were changed.",
    }
