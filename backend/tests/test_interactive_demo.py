"""Demo student actions must work without treating synthetic records as approved."""
from __future__ import annotations

from sqlalchemy import select

from app.models import Country, Field, Program, University
from app.services import catalog, costs, demo_details, eligibility, library


def _fixture(db):
    field = db.scalar(select(Field).where(Field.is_active.is_(True)).limit(1))
    assert field is not None
    country = db.get(Country, "DE")
    assert country is not None
    university = University(
        canonical_name="Alder University of Imaginary Studies",
        slug="demo-mass-university-999999",
        country_code=country.code,
        external_identifiers={
            "demo_fixture": True,
            "synthetic": True,
            **demo_details.build_demo_details(999999, country.code),
        },
    )
    db.add(university)
    db.flush()
    program = Program(
        university_id=university.id, country_code=country.code,
        canonical_name="Master of Science in Fictional Accounting — SYNTHETIC DEMO",
        slug="demo-mass-prog-999999-test", degree_level="masters",
        field_id=field.id, is_active=True, publication_status="published",
    )
    db.add(program)
    db.flush()
    return program


def test_demo_student_actions(db, make_profile):
    program = _fixture(db)
    user, profile = make_profile(intended_degree_level="masters")
    assert catalog.student_visible_program(db, program)
    detail = catalog.get_program(db, program.id)
    assert detail["university"]["is_demo"]
    assert detail["demo_department"] == f"Department of {detail['field']['display_name']}"
    assert detail["official_program_url"] is None
    assert detail["tuition_summary"]["status"] == "unverified"

    saved = library.save_program(db, user, program.id, "fictional example")
    assert saved["program"]["university"]["is_demo"]
    assert library.list_saved(db, user)[0]["program_id"] == program.id
    comparison = library.compare_programs(db, [program.id], profile)
    item = comparison["items"][0]
    assert item["is_demo"] and item["tuition"]["status"] == "unverified"
    assert item["eligibility_status"] == "unknown_needs_review"
    assert "fictional" in item["demo_note"].lower()
    stored = library.create_comparison(db, user, "Example only", [program.id])
    assert stored["program_ids"] == [program.id]

    estimate = costs.calculate(db, program_id=program.id)
    assert estimate["total"] is not None
    assert estimate["total_status"] == "unverified"
    assert estimate["assumptions"]["duration_months"] == 24
    assert "fictional" in estimate["demo_note"].lower()
    assert all(i["amount"] > 0 and i["status"] == "unverified" for i in estimate["items"])
    assert eligibility.evaluate_for_program(db, profile, program.id)["status"] == "unknown_needs_review"


def test_non_demo_fixture_is_not_interactive(db):
    program = _fixture(db)
    university = db.get(University, program.university_id)
    university.external_identifiers = {"demo_fixture": True}
    db.flush()
    assert not catalog.student_visible_program(db, program)
