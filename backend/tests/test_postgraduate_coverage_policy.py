"""Unit checks for genuine postgraduate coverage counting and public visibility."""
from types import SimpleNamespace

from app.ingestion.postgraduate_coverage_cli import summarize_countries
from app.services import catalog


def test_empty_countries_stay_empty_no_200_fake_rows():
    rows = summarize_countries([('AA', 'Example A'), ('BB', 'Example B')],
                               {'AA': {'university_count': 3, 'program_count': 10,
                                       'masters': 8, 'phd': 2, 'field_count': 4}},
                               {'AA': 5}, 200)
    assert rows[0]['shortfall'] == 197
    assert rows[1]['published_universities'] == 0
    assert rows[1]['shortfall'] == 200
    assert rows[0]['source_identified_unpublished_candidates'] == 5
    assert rows[1]['source_identified_unpublished_candidates'] == 0


def test_postgraduate_visibility_only(monkeypatch):
    monkeypatch.setattr(catalog, 'institution_is_approved', lambda db, uid: True)
    p = SimpleNamespace(publication_status='published', is_active=True,
                        university_id='some-id', degree_level='masters')
    assert catalog.student_visible_program(None, p) is True
    p.degree_level = 'phd'
    assert catalog.student_visible_program(None, p) is True
    for degree in ('bachelors', 'diploma', 'certificate', 'other'):
        p.degree_level = degree
        assert not catalog.student_visible_program(None, p)
    p.degree_level = 'masters'
    p.publication_status = 'candidate'
    assert not catalog.student_visible_program(None, p)


def test_no_other_levels_in_public_filters():
    assert catalog.DEGREE_LEVELS == ('masters', 'phd')


def test_shortlist_excludes_wrong_level_and_specialization_even_without_named_award():
    from app.services.recommendations import _hard_constraints
    profile = SimpleNamespace(intended_degree_level='phd', desired_degree_title=None,
                              field_id='robotics-field', country_preferences=[])
    good = SimpleNamespace(degree_level='phd', field_id='robotics-field',
                           canonical_name='Doctor of Philosophy in Robotics', country_code='GB')
    wrong_field = SimpleNamespace(degree_level='phd', field_id='medicine-field',
                                  canonical_name='PhD in Medicine', country_code='GB')
    wrong_level = SimpleNamespace(degree_level='masters', field_id='robotics-field',
                                  canonical_name='Master of Robotics', country_code='GB')
    allowed, excluded = _hard_constraints(None, profile, [good, wrong_field, wrong_level], {})
    assert allowed == [good]
    assert excluded[0][1] == ['different_specialization_or_unverified_field']
    assert excluded[1][1] == ['different_degree_level']
