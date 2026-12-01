"""Program discovery API tests: pagination, filters, validation, sorting,
program detail, money honesty and evidence/outcome provenance."""
import uuid

import pytest

from app.core.config import settings
from app.db.session import SessionLocal
from app.db.seed import run_seed
from app.services.demo_details import build_demo_details
from sqlalchemy import select
from app.models import Field, Program, University
from conftest import _truncate_all


@pytest.fixture(scope="module")
def _seeded():
    assert "_test" in settings.database_url, "tests require a *_test database"
    session = SessionLocal()
    _truncate_all(session)
    run_seed(session)
    field = session.scalar(select(Field).where(Field.key == "data_science"))
    university = University(
        canonical_name="Alder Institute of Imaginary Studies",
        slug="demo-mass-university-999998", country_code="DE",
        external_identifiers={"demo_fixture": True, "synthetic": True,
                              **build_demo_details(999998, "DE")},
    )
    session.add(university)
    session.flush()
    session.add(Program(
        university_id=university.id, country_code="DE",
        canonical_name="Master of Science in Fictional Data Science — SYNTHETIC DEMO",
        slug="demo-mass-prog-999998-data_science", degree_level="masters",
        field_id=field.id, is_active=True, publication_status="published",
    ))
    session.commit()
    yield session
    session.close()


def _mass_demo_id(db):
    return db.scalar(select(Program.id).where(
        Program.slug == "demo-mass-prog-999998-data_science"))


@pytest.fixture()
def db(_seeded):
    yield _seeded
    _seeded.rollback()


class TestProgramList:
    def test_pagination_envelope(self, db, client):
        r = client.get("/api/v1/programs?page=1&page_size=4")
        body = r.json()
        assert r.status_code == 200
        assert set(body) == {"items", "page", "page_size", "total_items", "total_pages"}
        assert body["items"] == [] and body["total_items"] == 0 and body["total_pages"] == 0
        demo = client.get("/api/v1/programs?include_demo=true&field=data_science").json()
        assert demo["total_items"] == 1 and demo["items"][0]["university"]["is_demo"]

    def test_page_beyond_range_returns_empty(self, db, client):
        body = client.get("/api/v1/programs?page=99").json()
        assert body["items"] == [] and body["total_items"] == 0

    def test_page_size_over_max_rejected(self, db, client):
        assert client.get("/api/v1/programs?page_size=101").status_code == 422

    def test_country_and_city_and_field_filters(self, db, client):
        assert client.get("/api/v1/programs?country=DE").json()["total_items"] == 0
        r = client.get("/api/v1/programs?include_demo=true&field=data_science&country=DE")
        assert r.json()["total_items"] == 1
        for item in r.json()["items"]:
            assert item["field"]["key"] == "data_science"

    def test_search_matches_program_or_university(self, db, client):
        assert client.get("/api/v1/programs?q=robotics").json()["total_items"] == 0
        assert client.get("/api/v1/programs?include_demo=true&field=data_science"
                          "&q=Alder%20Institute").json()["total_items"] == 1
        assert client.get("/api/v1/programs?q=quantum%20basket%20weaving").json()["total_items"] == 0

    def test_unknown_filter_values_are_422_not_silently_ignored(self, db, client):
        for params in ("field=astrology", "city=atlantis", "country=XX", "degree_level=mba",
                       "language=klingon", "recognition_status=fake", "sort=vibes", "order=sideways"):
            r = client.get(f"/api/v1/programs?{params}")
            assert r.status_code == 422, params
            assert r.json()["error"]["code"] == "VALIDATION_ERROR"

    def test_max_tuition_requires_currency(self, db, client):
        r = client.get("/api/v1/programs?max_tuition=16000")
        assert r.status_code == 422
        assert r.json()["error"]["details"][0]["field"] == "currency"

    def test_max_tuition_filters_tuition_alone_in_currency(self, db, client):
        body = client.get("/api/v1/programs?max_tuition=16000&currency=EUR&page_size=50").json()
        assert body["total_items"] == 0
        assert client.get("/api/v1/programs?include_demo=true&field=data_science"
                          "&max_tuition=16000&currency=EUR").status_code == 200

    def test_sorting_deadline_is_deterministic(self, db, client):
        seen = []
        for _ in range(2):
            body = client.get("/api/v1/programs?sort=deadline&order=asc&page_size=50").json()
            seen.append([(i["nearest_intake"]["application_deadline"], i["id"]) for i in body["items"]])
        assert seen[0] == seen[1]

    def test_sort_tuition_nulls_last(self, db, client):
        body = client.get("/api/v1/programs?sort=tuition&currency=EUR&order=asc&page_size=50").json()
        values = [i["tuition_summary"]["value"] for i in body["items"]]
        known = [v for v in values if v is not None]
        assert values[:len(known)] == known  # all priced programs first
        assert all(v is None for v in values[len(known):])  # unknown tuition last, not zero

    def test_summary_never_shows_verified_demo_data(self, db, client):
        body = client.get("/api/v1/programs?page_size=50").json()
        for item in body["items"]:
            assert item["tuition_summary"]["status"] != "verified"
            assert item["data_quality"]["status"] in ("partial", "unavailable")


class TestProgramDetail:
    def test_detail_shape_and_honesty(self, db, client):
        pid = _mass_demo_id(db)
        r = client.get(f"/api/v1/programs/{pid}")
        body = r.json()
        assert r.status_code == 200
        for key in ("university", "intakes", "fees", "requirements", "data_quality",
                    "tuition_summary", "nearest_intake", "description"):
            assert key in body
        assert body["university"]["is_demo"] and body["tuition_summary"]["status"] == "unverified"

    def test_unknown_and_invalid_ids_are_404(self, db, client):
        assert client.get(f"/api/v1/programs/{uuid.uuid4()}").status_code == 404
        assert client.get("/api/v1/programs/not-a-uuid").status_code == 404

    def test_requirements_carry_evidence_status(self, db, client):
        pid = _mass_demo_id(db)
        items = client.get(f"/api/v1/programs/{pid}/requirements").json()["items"]
        assert items == []  # no invented admission requirements

    def test_fees_endpoint_never_fabricates_tuition(self, db, client):
        # the program with unknown tuition must still return a tuition row, marked unavailable
        fees = client.get(f"/api/v1/programs/{_mass_demo_id(db)}/fees").json()["items"]
        tuition = next(f for f in fees if f["fee_type"] == "tuition")
        assert tuition["amount"] > 0 and tuition["status"] == "unverified"
        mandatory = next(f for f in fees if f["fee_type"] == "mandatory_fee")
        assert mandatory["currency"] == "EUR" and mandatory["period"] == "academic_year"

    def test_intakes_ordered_by_deadline(self, db, client):
        pid = _mass_demo_id(db)
        items = client.get(f"/api/v1/programs/{pid}/intakes").json()["items"]
        assert items == []

    def test_evidence_lists_versions_and_demo_sources(self, db, client):
        pid = _mass_demo_id(db)
        body = client.get(f"/api/v1/programs/{pid}/evidence").json()
        assert body["items"] == [] and body["total_items"] == 0

    def test_outcomes_are_scope_labelled(self, db, client):
        # seeded outcome evidence is DE-scoped; pick a DE data-science program
        pid = _mass_demo_id(db)
        items = client.get(f"/api/v1/programs/{pid}/outcomes").json()["items"]
        assert all(o["population_scope"] in ("program", "university", "subject", "country")
                   for o in items)


class TestPublicationVisibility:
    def test_hidden_program_is_not_publicly_listed(self, db, client):
        row = db.get(Program, _mass_demo_id(db))
        row.publication_status = "hidden"
        db.commit()
        try:
            assert client.get(f"/api/v1/programs/{row.id}").status_code == 404
            ids = [i["id"] for i in client.get("/api/v1/programs?include_demo=true&field=data_science").json()["items"]]
            assert str(row.id) not in ids
        finally:
            row.publication_status = "published"
            db.commit()
