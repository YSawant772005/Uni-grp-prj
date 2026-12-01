"""Non-DB safety tests for automatic evidence checks."""
from __future__ import annotations

from app.services.program_verification import classify_status


def test_pre_review_requires_human_publication_even_when_complete():
    assert classify_status(institution_approved=True, source_identity=True,
                           source_page_verified=True, eligible=True) == 'ready_for_manual_review'


def test_unverified_page_never_becomes_verified_by_checking():
    assert classify_status(institution_approved=True, source_identity=True,
                           source_page_verified=False, eligible=False) == 'needs_official_page_evidence'


def test_missing_institution_review_blocks():
    assert classify_status(institution_approved=False, source_identity=True,
                           source_page_verified=True, eligible=False) == 'needs_identity_review'


def test_missing_source_identity_blocks():
    assert classify_status(institution_approved=True, source_identity=False,
                           source_page_verified=True, eligible=False) == 'needs_identity_review'


def test_other_evidence_blockers_remain_blocking():
    assert classify_status(institution_approved=True, source_identity=True,
                           source_page_verified=True, eligible=False) == 'needs_evidence'


def test_next_actions_requires_human_review_and_links():
    from app.services.program_verification import suggested_next_actions
    actions = suggested_next_actions(
        program_id='a-program', university_id='u-institution',
        institution_approved=False, accepted_identity=True,
        website_status='candidate', page_status='candidate',
        registry_status='unavailable', has_candidate_url=False,
        eligible=False, reason='Institution approval required.',
    )
    codes = [item['code'] for item in actions]
    assert 'institution_review' in codes
    assert 'official_page' in codes
    assert all(item['path'].startswith('/admin/') for item in actions)
    assert not any('published' in item['code'] for item in actions)


def test_next_actions_ready_still_requires_manual_review():
    from app.services.program_verification import suggested_next_actions
    actions = suggested_next_actions(
        program_id='id', university_id='uid', institution_approved=True,
        accepted_identity=True, website_status='verified', page_status='verified',
        registry_status='unavailable', has_candidate_url=True, eligible=True, reason=None,
    )
    assert [a['code'] for a in actions] == ['human_publication']
