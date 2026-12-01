"""Catalogue search and detail queries (discovery).

Documented filter semantics (API_Contract §4.3/§5.4):
* ``max_tuition`` filters TUITION ALONE (never total cost) and only compares fees
  recorded in the requested ``currency``; no cross-currency conversion here.
* ``q`` is a case-insensitive substring match on program or university name.
* Unknown filter values raise 422 instead of being silently ignored.
* Fact statuses shown are evidence statuses; seeded demo fixtures are never ``verified``.
* Missing money is returned as ``amount=None`` with status ``unavailable`` — never 0.
"""
from __future__ import annotations

import uuid
from datetime import date

from sqlalchemy import and_, asc, desc, exists, func, or_, select
from sqlalchemy.orm import Session, defer

from app.core.config import settings
from app.core.errors import ApiError
from app.services import demo_details as demo
from app.services.program_evidence import official_program_page, official_registry_page, public_program_page_url
from app.models import (
    AdmissionRequirement,
    Campus,
    City,
    Country,
    FactEvidence,
    FactRecord,
    FactVersion,
    Field,
    StudentProfile,
    ProfileCountryPreference,
    InstitutionReview,
    Program,
    ProgramIdentifier,
    ProgramFee,
    ProgramIntake,
    ProgramOutcomeEvidence,
    Source,
    SourceDocument,
    University,
)

POSTGRAD_LEVELS = ("masters", "phd")
DEGREE_LEVELS = POSTGRAD_LEVELS
LANGUAGES = ("en", "de", "nl", "fr", "es", "other")
SORT_FIELDS = ("name", "deadline", "tuition", "country")
RECOGNITION_STATUSES = ("official", "candidacy", "unknown", "not_officially_recognized", "other")
# statuses whose amounts may be surfaced as a price summary (never fabricated)
PRICING_STATUSES = ("verified", "estimated", "unverified", "stale", "conflicted", "unavailable")
_STATUS_RANK = {s: i for i, s in enumerate(
    ("verified", "estimated", "unverified", "stale", "conflicted", "unavailable"))}


def institution_approved_clause():
    """SQL predicate shared by every student-facing program lookup.

    Real universities require an approved institution review. Demo fixtures are
    never eligible for the public postgraduate catalogue.
    """
    approved = select(InstitutionReview.university_id).where(
        InstitutionReview.status == "approved")
    demos = select(University.id).where(
        University.external_identifiers["demo_fixture"].astext == "true")
    return and_(Program.university_id.in_(approved),
                Program.university_id.not_in(demos))


def interactive_program_clause():
    """Approved offerings plus clearly marked mass fixtures in local demo mode."""
    if settings.is_production:
        return institution_approved_clause()
    return or_(institution_approved_clause(), and_(
        University.slug.like(f"{demo.MASS_SLUG_PREFIX}%"),
        University.external_identifiers["demo_fixture"].astext == "true",
        University.external_identifiers[demo.DEMO_DETAILS_KEY].is_not(None),
    ))


def interactive_demo_university(university: University | None) -> bool:
    return bool(not settings.is_production and university is not None
                and demo.is_mass_demo(university) and demo.get_demo_details(university))


def institution_is_approved(db: Session, university_id: uuid.UUID) -> bool:
    university = db.get(University, university_id)
    if university is None:
        return False
    if (university.external_identifiers or {}).get("demo_fixture"):
        return False
    return db.scalar(select(InstitutionReview.id).where(
        InstitutionReview.university_id == university_id,
        InstitutionReview.status == "approved").limit(1)) is not None


def student_visible_program(db: Session, program: Program) -> bool:
    return (program.publication_status == "published" and program.is_active
            and program.degree_level in POSTGRAD_LEVELS
            and (institution_is_approved(db, program.university_id)
                 or interactive_demo_university(db.get(University, program.university_id))))


def _err(field: str, message: str) -> ApiError:
    return ApiError(422, "VALIDATION_ERROR", "One or more fields are invalid.",
                    [{"field": field, "code": "unknown_value", "message": message}])


def _require_known(db: Session, model, column, value, label: str):
    if value is None:
        return
    if db.scalar(select(model).where(column == value).limit(1)) is None:
        raise _err(label, f"Unknown {label} filter '{value}'.")


# --------------------------------------------------------------------------- context

def _page_context(db: Session, program_ids: list[uuid.UUID]) -> dict:
    """Batch-load related rows for a page of programs (fixed number of queries)."""
    ctx: dict = {"intakes": {}, "fees": {}, "requirements": {}, "facts": {},
                 "outcomes": {}, "fields": {}, "program_facts": {}, "accepted_program_keys": set()}
    if not program_ids:
        return ctx

    for row in db.scalars(select(ProgramIntake).where(ProgramIntake.program_id.in_(program_ids))
                          .order_by(ProgramIntake.application_deadline.nulls_last(),
                                    ProgramIntake.intake_year, ProgramIntake.intake_term)):
        ctx["intakes"].setdefault(row.program_id, []).append(row)
    for row in db.scalars(select(ProgramFee).where(ProgramFee.program_id.in_(program_ids))
                          .order_by(ProgramFee.id)):
        ctx["fees"].setdefault(row.program_id, []).append(row)
    for row in db.scalars(select(AdmissionRequirement)
                          .where(AdmissionRequirement.program_id.in_(program_ids))
                          .order_by(AdmissionRequirement.group_key, AdmissionRequirement.id)):
        ctx["requirements"].setdefault(row.program_id, []).append(row)
    for row in db.scalars(select(ProgramOutcomeEvidence)
                          .where(ProgramOutcomeEvidence.program_id.in_(program_ids))):
        ctx["outcomes"].setdefault(row.program_id, []).append(row)
    ctx["fields"] = {f.id: {"key": f.key, "display_name": f.display_name}
                     for f in db.scalars(select(Field))}
    ctx["accepted_program_keys"] = set(db.execute(select(
        ProgramIdentifier.program_id, ProgramIdentifier.source_id, ProgramIdentifier.external_key)
        .where(ProgramIdentifier.program_id.in_(program_ids), ProgramIdentifier.claim_status == "accepted")).all())

    # fact provenance for the programs' fees/requirements/outcomes
    fact_rows = db.execute(
        select(FactRecord, FactVersion, FactEvidence, SourceDocument, Source)
        .join(FactVersion, FactVersion.id == FactRecord.current_version_id, isouter=True)
        .join(FactEvidence, FactEvidence.fact_version_id == FactVersion.id, isouter=True)
        .join(SourceDocument, SourceDocument.id == FactEvidence.source_document_id, isouter=True)
        .join(Source, Source.id == SourceDocument.source_id, isouter=True)
        .options(defer(SourceDocument.content_excerpt))
        .where(FactRecord.entity_type == "program", FactRecord.entity_id.in_(program_ids))
    ).all()
    for rec, ver, evidence, doc, src in fact_rows:
        ctx["facts"][rec.id] = _provenance(rec, ver, doc, src)
        entry = ctx["program_facts"].setdefault(rec.entity_id, {}).setdefault(
            rec.id, {"record": rec, "version": ver, "evidence": []})
        if evidence and doc and src:
            entry["evidence"].append((evidence, doc, src))
    return ctx


def _provenance(rec: FactRecord, ver: FactVersion | None, doc: SourceDocument | None,
                src: Source | None) -> dict:
    source = None
    if doc is not None and src is not None:
        source = {
            "source_id": src.id,
            "title": doc.title,
            "url": doc.canonical_url,
            "retrieved_at": doc.retrieved_at,
            "verified_at": ver.reviewed_at if ver is not None else None,
        }
    return {
        "status": rec.current_status,
        "version_number": ver.version_number if ver is not None else None,
        "value": ver.normalized_value_json if ver is not None else None,
        "extraction_method": ver.extraction_method if ver is not None else None,
        "source": source,
    }


# --------------------------------------------------------------------------- shaping

def _tuition_fee_for(fees: list[ProgramFee]) -> ProgramFee | None:
    tuition = [f for f in fees if f.fee_type == "tuition"]
    if not tuition:
        return None
    tuition.sort(key=lambda f: (_STATUS_RANK.get(f.status, 9), str(f.id)))
    tuition.sort(key=lambda f: f.academic_year or "", reverse=True)  # stable: newest year first
    return tuition[0]


def _money_object(fee: ProgramFee | None, provenance: dict | None) -> dict:
    if fee is None:
        return {"value": None, "unit": None, "period": None, "academic_year": None,
                "applicable_intake": None, "status": "unavailable", "source": None}
    return {
        "value": fee.amount,
        "unit": fee.currency,
        "period": fee.period,
        "academic_year": fee.academic_year,
        "applicable_intake": None,
        "status": provenance.get("status", fee.status) if provenance else fee.status,
        "source": provenance.get("source") if provenance else None,
    }


def _data_quality(tuition_status: str | None, requirement_statuses: list[str],
                  has_intake: bool, has_program_outcomes: bool) -> dict:
    warnings: list[str] = []
    if tuition_status is None:
        warnings.append("tuition_not_available")
    elif tuition_status != "verified":
        warnings.append("tuition_not_verified")
    if not requirement_statuses or any(s != "verified" for s in requirement_statuses):
        warnings.append("requirements_not_verified")
    if not has_intake:
        warnings.append("intake_deadline_unknown")
    if not has_program_outcomes:
        warnings.append("no_program_level_outcome_data")
    if tuition_status is None and not requirement_statuses:
        status = "unavailable"
    elif warnings:
        status = "partial"
    else:
        status = "verified"
    return {"status": status, "last_verified_at": None, "warnings": warnings}


def _summary(program: Program, university: University, city: City | None, ctx: dict) -> dict:
    from app.services.program_quality import academic_completeness, source_verification
    intakes = ctx["intakes"].get(program.id, [])
    fees = ctx["fees"].get(program.id, [])
    reqs = ctx["requirements"].get(program.id, [])
    tuition = _tuition_fee_for(fees)
    prov = ctx["facts"].get(tuition.fact_id) if tuition and tuition.fact_id else None
    demo_tuition = None if tuition else demo.demo_tuition_money(program, university)
    tuition_status = (prov.get("status", tuition.status) if prov and tuition
                      else (tuition.status if tuition else
                            ("unverified" if demo_tuition else None)))
    duration_min = program.duration_min_months or (12 if demo_tuition else None)
    duration_max = program.duration_max_months or (24 if demo_tuition else None)
    field = ctx["fields"].get(program.field_id)
    is_demo = bool((university.external_identifiers or {}).get("demo_fixture"))

    today = date.today()
    upcoming = [i for i in intakes if i.application_deadline and i.application_deadline >= today]
    nearest = (upcoming or intakes or [None])[0]

    return {
        "id": program.id,
        "name": program.canonical_name,
        "slug": program.slug,
        "degree_level": program.degree_level,
        "field": field,
        "demo_department": demo.demo_department(university.slug, field["display_name"])
        if is_demo and field else None,
        "country_code": program.country_code,
        "duration_min_months": duration_min,
        "duration_max_months": duration_max,
        "duration_months": duration_max,
        "language": program.delivery_language,
        "study_mode": program.study_mode,
        "university": {
            "id": university.id,
            "name": university.canonical_name,
            "country_code": university.country_code,
            "recognition_status": university.recognition_status,
            "city": city.name if city else None,
            "official_website_url": university.official_website_url,
            "is_demo": is_demo,
            "amenities": demo.demo_amenities(university),
            "campus_setting": demo.demo_campus_setting(university),
        },
        "nearest_intake": (
            {"intake_year": nearest.intake_year, "intake_term": nearest.intake_term,
             "application_deadline": nearest.application_deadline,
             "is_open_for_applications": nearest.is_open_for_applications}
            if nearest else None
        ),
        "tuition_summary": demo_tuition or _money_object(tuition, prov),
        "demo_note": demo.demo_notice(university),
        "data_quality": _data_quality(
            tuition_status,
            [ctx["facts"].get(r.source_fact_id, {}).get("status", "unverified") for r in reqs],
            has_intake=bool(intakes),
            has_program_outcomes=bool(ctx["outcomes"].get(program.id)),
        ),
        "source_verification": source_verification(program, university, ctx),
        "academic_completeness": academic_completeness(program, ctx),
    }


def _requirement_item(req: AdmissionRequirement, ctx: dict) -> dict:
    prov = ctx["facts"].get(req.source_fact_id) if req.source_fact_id else None
    return {
        "id": req.id,
        "requirement_type": req.requirement_type,
        "requirement_key": req.requirement_key,
        "operator": req.operator,
        "expected_value": req.expected_value,
        "is_mandatory": req.is_mandatory,
        "group_key": req.group_key,
        "group_operator": req.group_operator,
        "applicability_notes": req.applicability_notes,
        "evidence": {"status": prov["status"] if prov else "unverified",
                     "source": prov.get("source") if prov else None},
    }


def _fee_item(fee: ProgramFee, ctx: dict) -> dict:
    prov = ctx["facts"].get(fee.fact_id) if fee.fact_id else None
    return {
        "id": fee.id,
        "fee_type": fee.fee_type,
        "amount": fee.amount,
        "currency": fee.currency,
        "period": fee.period,
        "academic_year": fee.academic_year,
        "student_category": fee.student_category,
        "is_mandatory": fee.is_mandatory,
        "status": prov.get("status", fee.status) if prov else fee.status,
        "provenance": prov,
    }


def _intake_item(intake: ProgramIntake) -> dict:
    return {
        "id": intake.id,
        "intake_year": intake.intake_year,
        "intake_term": intake.intake_term,
        "application_open_date": intake.application_open_date,
        "application_deadline": intake.application_deadline,
        "start_date": intake.start_date,
        "is_open_for_applications": intake.is_open_for_applications,
        "status": intake.status,
    }


# --------------------------------------------------------------------------- endpoints

def list_field_options(db: Session) -> dict:
    """All active taxonomy fields, alphabetically; not limited to published programmes.

    This endpoint makes no claim that each field has a currently published programme.
    Names and keys are read from the fields table, not hardcoded in the frontend.
    """
    rows = db.execute(
        select(Field.key, Field.display_name)
        .where(Field.is_active.is_(True))
        .order_by(func.lower(Field.display_name), Field.key)
    ).all()
    return {"items": [{"key": key, "display_name": name} for key, name in rows]}


def search_programs(db: Session, *, q=None, country=None, city=None, field=None,
                    degree_level=None, language=None, min_duration_months=None,
                    max_duration_months=None, max_tuition=None, currency=None,
                    recognition_status=None, page=1, page_size=20, sort="name", order="asc",
                    include_demo: bool = False) -> dict:
    # -- filter validation (422 on unknown values, per contract §4.3)
    _require_known(db, Field, Field.key, field, "field")
    _require_known(db, City, City.slug, city, "city")
    if country is not None:
        _require_known(db, Country, Country.code, country.upper(), "country")
    if degree_level is not None and degree_level not in DEGREE_LEVELS:
        raise _err("degree_level", f"degree_level must be one of {', '.join(DEGREE_LEVELS)}.")
    if language is not None and language not in LANGUAGES:
        raise _err("language", f"language must be one of {', '.join(LANGUAGES)}.")
    if recognition_status is not None and recognition_status not in RECOGNITION_STATUSES:
        raise _err("recognition_status",
                   f"recognition_status must be one of {', '.join(RECOGNITION_STATUSES)}.")
    if sort not in SORT_FIELDS:
        raise _err("sort", f"sort must be one of {', '.join(SORT_FIELDS)}.")
    if order not in ("asc", "desc"):
        raise _err("order", "order must be 'asc' or 'desc'.")
    if max_tuition is not None and currency is None:
        raise _err("currency", "currency is required when max_tuition is used "
                               "(tuition filtering compares only within one currency).")
    if currency is not None:
        currency = currency.upper()

    demo_clause = and_(
        University.slug.like(f"{demo.MASS_SLUG_PREFIX}%"),
        University.external_identifiers["demo_fixture"].astext == "true",
        University.external_identifiers[demo.DEMO_DETAILS_KEY].is_not(None),
    )
    if include_demo and not settings.is_production and field is not None:
        # Field browsing is demo-focused: use the narrow demo predicate only,
        # which keeps 56k results per field responsive.
        visibility = demo_clause
    else:
        visibility = institution_approved_clause()
        if include_demo and not settings.is_production:
            visibility = or_(visibility, demo_clause)
    conds = [Program.publication_status == "published", Program.is_active.is_(True),
             Program.degree_level.in_(POSTGRAD_LEVELS), visibility]
    # Browsing 21.6M generated programmes one-by-one is not useful. Until a
    # field is chosen, show one representative specialization per institution;
    # choosing a field still reaches all 386 specializations for every college.
    if include_demo and not settings.is_production and field is None:
        first_field = (select(Field.id).where(Field.is_active.is_(True))
                       .order_by(Field.key).limit(1).scalar_subquery())
        conds.append(Program.field_id == first_field)
    if q:
        like = f"%{q.strip()}%"
        conds.append(or_(Program.canonical_name.ilike(like), University.canonical_name.ilike(like)))
    if country:
        conds.append(Program.country_code == country.upper())
    if city:
        conds.append(City.slug == city)
    if field:
        conds.append(Program.field_id.in_(select(Field.id).where(Field.key == field)))
    if degree_level:
        conds.append(Program.degree_level == degree_level)
    if language:
        conds.append(Program.delivery_language == language)
    if recognition_status:
        conds.append(University.recognition_status == recognition_status)
    if min_duration_months is not None:
        conds.append(Program.duration_max_months >= min_duration_months)
    if max_duration_months is not None:
        conds.append(Program.duration_min_months <= max_duration_months)

    # tuition subquery conditions (correlated to Program); pricing never includes
    # 'unavailable' rows (their amount is NULL anyway)
    fee_conds = [ProgramFee.program_id == Program.id, ProgramFee.fee_type == "tuition",
                 ProgramFee.amount.is_not(None),
                 ProgramFee.status.in_(PRICING_STATUSES[:-1])]
    if currency is not None:
        fee_conds.append(ProgramFee.currency == currency)
    if max_tuition is not None:
        fee_conds.append(ProgramFee.amount <= max_tuition)

    deadline_sq = (select(func.min(ProgramIntake.application_deadline))
                   .where(ProgramIntake.program_id == Program.id)
                   .correlate(Program).scalar_subquery())
    tuition_sq = (select(func.min(ProgramFee.amount)).where(*fee_conds)
                  .correlate(Program).scalar_subquery())

    base = (select(Program, University, City)
            .join(University, Program.university_id == University.id)
            .outerjoin(Campus, Program.campus_id == Campus.id)
            .outerjoin(City, Campus.city_id == City.id)
            .where(*conds))
    if max_tuition is not None:
        base = base.where(exists(select(ProgramFee.id).where(*fee_conds)))

    total = db.scalar(select(func.count()).select_from(base.subquery())) or 0

    direction = desc if order == "desc" else asc
    if sort == "deadline":
        order_cols = [direction(deadline_sq).nulls_last()]
    elif sort == "tuition":
        order_cols = [direction(tuition_sq).nulls_last()]
    elif sort == "country":
        order_cols = [direction(Program.country_code)]
    else:
        order_cols = [direction(Program.canonical_name)]
    rows = db.execute(base.order_by(*order_cols, Program.id.asc())
                      .offset((page - 1) * page_size).limit(page_size)).all()

    ctx = _page_context(db, [r[0].id for r in rows])
    items = [_summary(program, university, city, ctx) for program, university, city in rows]
    return {
        "items": items,
        "page": page,
        "page_size": page_size,
        "total_items": total,
        "total_pages": (total + page_size - 1) // page_size,
    }


def profile_program_preview(db: Session, profile: StudentProfile, *, page=1, page_size=20) -> dict:
    """Show exact profile candidates, then closest available records as previews."""
    conditions = [Program.is_active.is_(True), Program.publication_status == "candidate",
                  Program.degree_level == profile.intended_degree_level,
                  Program.id.in_(select(ProgramIdentifier.program_id).where(
                      ProgramIdentifier.claim_status == "accepted")),
                  University.external_identifiers["demo_fixture"].astext != "true"]
    countries = [item.country_code for item in profile.country_preferences or []]
    if profile.field_id is not None:
        conditions.append((Program.field_id == profile.field_id) | Program.field_id.is_(None))
    if countries:
        conditions.append(Program.country_code.in_(countries))
    query = (select(Program, University, City)
             .join(University, Program.university_id == University.id)
             .outerjoin(Campus, Program.campus_id == Campus.id)
             .outerjoin(City, Campus.city_id == City.id)
             .where(*conditions))
    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
    exact_match = total > 0
    if not exact_match:
        conditions = [Program.is_active.is_(True), Program.publication_status == "candidate",
                      Program.degree_level == profile.intended_degree_level,
                      Program.id.in_(select(ProgramIdentifier.program_id).where(
                          ProgramIdentifier.claim_status == "accepted")),
                      University.external_identifiers["demo_fixture"].astext != "true"]
        query = (select(Program, University, City)
                 .join(University, Program.university_id == University.id)
                 .outerjoin(Campus, Program.campus_id == Campus.id)
                 .outerjoin(City, Campus.city_id == City.id)
                 .where(*conditions))
        total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
    rows = db.execute(query.order_by(Program.country_code, Program.canonical_name, Program.id)
                      .offset((page - 1) * page_size).limit(page_size)).all()
    context = _page_context(db, [row[0].id for row in rows])
    items = [_summary(program, university, city, context) for program, university, city in rows]
    for item in items:
        item["preview_only"] = True
        item["preview_notice"] = "Unverified candidate. This profile preview is not an approved or published programme."
    return {"items": items, "page": page, "page_size": page_size,
            "total_items": total, "total_pages": (total + page_size - 1) // page_size,
            "profile_match": {"degree_level": profile.intended_degree_level,
                              "field_selected": profile.field_id is not None,
                              "country_codes": countries, "exact_match": exact_match,
                              "availability_note": None if exact_match else
                              "No source-backed candidates match every selected profile preference yet. Showing candidates at your selected degree level. Specialization or country fit is not established."}}


def _load_program(db: Session, program_id: uuid.UUID):
    row = db.execute(
        select(Program, University, City)
        .join(University, Program.university_id == University.id)
        .outerjoin(Campus, Program.campus_id == Campus.id)
        .outerjoin(City, Campus.city_id == City.id)
        .where(Program.id == program_id,
               Program.publication_status == "published", Program.is_active.is_(True),
               Program.degree_level.in_(POSTGRAD_LEVELS), interactive_program_clause())
    ).first()
    if row is None:
        raise ApiError(404, "NOT_FOUND", "Program not found.")
    return row


def get_program(db: Session, program_id: uuid.UUID) -> dict:
    from app.services.program_descriptions import public_description
    program, university, city = _load_program(db, program_id)
    if interactive_demo_university(university):
        return _demo_program_detail(db, program, university, city)
    ctx = _page_context(db, [program.id])
    summary = _summary(program, university, city, ctx)
    description, description_source = public_description(db, program)
    summary.update({
        "description": description,
        "description_source": description_source,
        "official_registry_reference": official_registry_page(db, program),
        "official_program_url": public_program_page_url(db, program, university),
        "official_program_url_status": (
            "demo_fixture" if (university.external_identifiers or {}).get("demo_fixture")
            and program.official_program_url else official_program_page(db, program)["status"]),
        "intakes": [_intake_item(i) for i in ctx["intakes"].get(program.id, [])],
        "fees": ([_fee_item(f, ctx) for f in ctx["fees"].get(program.id, [])]
                 or demo.demo_fees(program, university)),
        "requirements": [_requirement_item(r, ctx) for r in ctx["requirements"].get(program.id, [])],
        "campus": ({"id": None, "name": None, "city": city.name} if city else None),
    })
    return summary


def _demo_program_detail(db: Session, program: Program, university: University,
                         city: City | None) -> dict:
    ctx = _page_context(db, [program.id])
    summary = _summary(program, university, city, ctx)
    summary["tuition_summary"] = demo.demo_tuition_money(program, university) or _money_object(None, None)
    summary.update({
        "description": program.description, "description_source": "fictional_demo",
        "official_registry_reference": None, "official_program_url": None,
        "official_program_url_status": "demo_fixture",
        "intakes": [], "fees": demo.demo_fees(program, university),
        "requirements": [],
        "campus": ({"id": None, "name": None, "city": city.name} if city else None),
        "preview_notice": demo.demo_notice(university),
    })
    return summary


def get_profile_demo_program(db: Session, profile: StudentProfile, program_id: uuid.UUID) -> dict:
    """Return a demo listing only when it matches the signed-in student's profile."""
    countries = [item.country_code for item in profile.country_preferences or []]
    conditions = [
        Program.id == program_id,
        Program.is_active.is_(True),
        Program.publication_status == "published",
        Program.degree_level == profile.intended_degree_level,
        University.external_identifiers["demo_fixture"].astext == "true",
    ]
    if profile.field_id is not None:
        conditions.append(Program.field_id == profile.field_id)
    if countries:
        conditions.append(Program.country_code.in_(countries))
    row = db.execute(
        select(Program, University, City)
        .join(University, Program.university_id == University.id)
        .outerjoin(Campus, Program.campus_id == Campus.id)
        .outerjoin(City, Campus.city_id == City.id)
        .where(*conditions)
    ).first()
    if row is None:
        raise ApiError(404, "NOT_FOUND", "Matching profile preview not found.")
    program, university, city = row
    ctx = _page_context(db, [program.id])
    summary = _summary(program, university, city, ctx)
    summary.update({
        "description": None,
        "description_source": None,
        "official_registry_reference": None,
        "official_program_url": None,
        "official_program_url_status": "fictional_demo",
        "intakes": [], "fees": demo.demo_fees(program, university), "requirements": [],
        "campus": ({"id": None, "name": None, "city": city.name} if city else None),
        "preview_only": True,
        "preview_notice": "Fictional demo listing for display only. It is not a real university or programme; client data is pending.",
    })
    return summary


def get_demo_program(db: Session, program_id: uuid.UUID) -> dict:
    """Public detail view for the clearly labelled fictional mass demo catalogue.

    Demo fixtures are never part of the approved real catalogue, so this route
    deliberately bypasses the approval check but requires the demo markers.
    """
    row = db.execute(
        select(Program, University, City)
        .join(University, Program.university_id == University.id)
        .outerjoin(Campus, Program.campus_id == Campus.id)
        .outerjoin(City, Campus.city_id == City.id)
        .where(Program.id == program_id, Program.is_active.is_(True),
                Program.publication_status == "published",
                Program.degree_level.in_(POSTGRAD_LEVELS),
                University.slug.like(f"{demo.MASS_SLUG_PREFIX}%"),
                University.external_identifiers["demo_fixture"].astext == "true",
                University.external_identifiers[demo.DEMO_DETAILS_KEY].is_not(None))
    ).first()
    if row is None or demo.get_demo_details(row[1]) is None:
        raise ApiError(404, "NOT_FOUND", "Demo program not found.")
    program, university, city = row
    return _demo_program_detail(db, program, university, city)


def get_requirements(db: Session, program_id: uuid.UUID) -> list[dict]:
    program, university, _ = _load_program(db, program_id)
    if interactive_demo_university(university):
        return []
    ctx = _page_context(db, [program.id])
    return [_requirement_item(r, ctx) for r in ctx["requirements"].get(program.id, [])]


def get_fees(db: Session, program_id: uuid.UUID) -> list[dict]:
    program, university, _ = _load_program(db, program_id)
    if interactive_demo_university(university):
        return demo.demo_fees(program, university)
    ctx = _page_context(db, [program.id])
    fees = ctx["fees"].get(program.id, [])
    items = [_fee_item(f, ctx) for f in fees]
    if not fees:
        items = demo.demo_fees(program, university)
    if not any(f.fee_type == "tuition" for f in fees) and not items:
        # explicitly surface "no tuition data" instead of hiding it
        items.append(_fee_item(ProgramFee(program_id=program.id, fee_type="tuition",
                                          amount=None, currency=None, period=None,
                                          status="unavailable"), ctx))
    return items


def get_intakes(db: Session, program_id: uuid.UUID) -> list[dict]:
    program, university, _ = _load_program(db, program_id)
    if interactive_demo_university(university):
        return []
    ctx = _page_context(db, [program.id])
    return [_intake_item(i) for i in ctx["intakes"].get(program.id, [])]


def get_evidence(db: Session, program_id: uuid.UUID, *, page=1, page_size=20) -> dict:
    program, _, _ = _load_program(db, program_id)
    total = db.scalar(select(func.count()).select_from(FactRecord).where(
        FactRecord.entity_type == "program", FactRecord.entity_id == program.id,
        FactRecord.fact_key != "program_description")) or 0
    records = db.scalars(
        select(FactRecord).where(FactRecord.entity_type == "program",
                                 FactRecord.entity_id == program.id,
                                 FactRecord.fact_key != "program_description")
        .order_by(FactRecord.fact_key, FactRecord.id)
        .offset((page - 1) * page_size).limit(page_size)).all()

    items = []
    for rec in records:
        versions = db.scalars(
            select(FactVersion).where(FactVersion.fact_record_id == rec.id)
            .order_by(FactVersion.version_number.desc())).all()
        ev_rows = db.execute(
            select(FactEvidence, SourceDocument, Source)
            .join(SourceDocument, SourceDocument.id == FactEvidence.source_document_id, isouter=True)
            .join(Source, Source.id == SourceDocument.source_id, isouter=True)
            .where(FactEvidence.fact_version_id.in_([v.id for v in versions]))
        ).all() if versions else []
        items.append({
            "fact_id": rec.id,
            "fact_key": rec.fact_key,
            "applicability_key": rec.applicability_key,
            "current_status": rec.current_status,
            "current_version_id": rec.current_version_id,
            "versions": [
                {"version_number": v.version_number, "value": v.normalized_value_json,
                 "status": v.status, "extraction_method": v.extraction_method,
                 "applicable_intake_year": v.applicable_intake_year,
                 "applicable_intake_term": v.applicable_intake_term,
                 "created_at": v.created_at}
                for v in versions
            ],
            "sources": [
                {"source_id": src.id if src else None,
                 "title": doc.title if doc else None,
                 "url": doc.canonical_url if doc else None,
                 "retrieved_at": doc.retrieved_at if doc else None,
                 "http_status": doc.http_status if doc else None,
                 "fetch_status": doc.fetch_status if doc else None,
                 "excerpt": ev.evidence_excerpt,
                 "locator": ev.evidence_locator,
                 "supports_or_conflicts": ev.supports_or_conflicts}
                for ev, doc, src in ev_rows
            ],
        })
    return {"items": items, "page": page, "page_size": page_size, "total_items": total,
            "total_pages": (total + page_size - 1) // page_size}


def get_outcomes(db: Session, program_id: uuid.UUID) -> list[dict]:
    program, _, _ = _load_program(db, program_id)
    rows = db.scalars(
        select(ProgramOutcomeEvidence).where(
            or_(
                ProgramOutcomeEvidence.program_id == program.id,
                and_(ProgramOutcomeEvidence.university_id == program.university_id,
                     ProgramOutcomeEvidence.field_id.is_(None)),
                and_(ProgramOutcomeEvidence.field_id == program.field_id,
                     or_(ProgramOutcomeEvidence.country_code == program.country_code,
                         ProgramOutcomeEvidence.country_code.is_(None))),
                and_(ProgramOutcomeEvidence.country_code == program.country_code,
                     ProgramOutcomeEvidence.field_id.is_(None),
                     ProgramOutcomeEvidence.university_id.is_(None)),
            )
        ).order_by(ProgramOutcomeEvidence.population_scope, ProgramOutcomeEvidence.id)).all()
    return [
        {
            "metric_key": r.metric_key,
            "metric_value": r.metric_value,
            "metric_unit": r.metric_unit,
            "currency": r.currency,
            "cohort_label": r.cohort_label,
            "cohort_year": r.cohort_year,
            "sample_size": r.sample_size,
            "population_scope": r.population_scope,
            "methodology_note": r.methodology_note,
            "applies_to_this_program": r.program_id == program.id,
            "provenance": None,
        }
        for r in rows
    ]
