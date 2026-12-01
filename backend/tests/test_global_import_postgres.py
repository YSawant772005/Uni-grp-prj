"""Opt-in end-to-end test on a dedicated empty disposable PostgreSQL database.

Never uses DATABASE_URL or the shared destructive db fixture.
"""
import json
import os

import pytest
from sqlalchemy import create_engine, inspect, select, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from app.db.base import Base
from app.models import Program, User, StudentProfile, ProgramIdentifier
from app.ingestion import pipeline, program_import as importer
from app.ingestion.global_import import cap_plan
from app.ingestion.http import HttpResult
from app.ingestion.adapters.cricos import RESOURCE_ID


@pytest.mark.skipif(not os.environ.get('GLOBAL_IMPORT_TEST_DATABASE_URL'), reason='dedicated PostgreSQL URL required')
def test_atomic_preserving_candidate_import_resume_and_rollback(tmp_path, monkeypatch):
    url = make_url(os.environ['GLOBAL_IMPORT_TEST_DATABASE_URL'])
    assert (url.host, url.port, url.database, url.username) == (
        '127.0.0.1', 55439, 'uni_shortlist_global_import_test', 'uni_shortlist_test')
    engine = create_engine(url)
    assert not inspect(engine).get_table_names(), 'This test only initializes an empty disposable database'
    Base.metadata.create_all(engine)
    with engine.begin() as connection:
        connection.execute(text('CREATE TABLE alembic_version (version_num varchar(32) PRIMARY KEY)'))
        connection.execute(text("INSERT INTO alembic_version VALUES ('test-fixture')"))
    with Session(engine) as db:
        user = User(email='preserve@example.test', password_hash='test-only', display_name='Preserve test user')
        db.add(user)
        db.flush()
        db.add(StudentProfile(user_id=user.id))
        db.commit()
    metadata = {'success':True,'result':{'name':'cricos','license_id':'cc-by-2.5',
        'resources':[{'id':RESOURCE_ID,'last_modified':'2026-09-30T21:39:31'}]}}
    row = {'_id':1,'CRICOS Provider Code':'00002J','Institution Name':'Macquarie University (Macquarie)',
           'CRICOS Course Code':'001396M','Course Name':'Master of Clinical Psychology',
           'Course Level':'Masters Degree (Coursework)','Expired':'No','Dual Qualification':'No'}
    rows = [row]
    class Fetcher:
        def __init__(self, **kwargs):pass
        def __enter__(self):return self
        def __exit__(self, *args):pass
        def get(self, url, **kwargs):
            return HttpResult(url, 200, json.dumps({'success':True,'result':{'records':rows,'total':len(rows)}}).encode())
    monkeypatch.setattr(importer, 'Fetcher', Fetcher)
    meta = tmp_path/'metadata.json'
    meta.write_text(json.dumps(metadata))
    # Deliberately contradictory fixture: two source providers claiming one name.
    rows.append({**row, 'CRICOS Provider Code':'00003G', 'CRICOS Course Code':'001397A'})
    importer.capture('au_cricos_masters', tmp_path/'collision', meta, limit=50000, pages=10)
    with Session(engine) as db:
        held = importer.selection(db, tmp_path/'collision'/'manifest.json')
        assert not held['programmes']
        assert len(held['held_institutions']) == 2
        assert all(v['reason']=='multiple_source_providers_share_name_requires_identity_review'
                   for v in held['held_institutions'].values())
    rows.pop()
    importer.capture('au_cricos_masters', tmp_path/'snapshot', meta, limit=50000, pages=10)
    backup = tmp_path/'test-backup-marker'
    backup.write_bytes(b'isolated test fixture only')
    with Session(engine) as db:
        planned = cap_plan(importer.plan(db, [tmp_path/'snapshot'/'manifest.json'], backup), 50000)
    assert planned['expected_programmes'] == 1
    real_run = pipeline.run_source
    def fail_after_persistence(*args, **kwargs):
        real_run(*args, **kwargs)
        raise RuntimeError('simulated interruption after pipeline writes')
    monkeypatch.setattr(pipeline, 'run_source', fail_after_persistence)
    with pytest.raises(RuntimeError, match='simulated interruption'):
        importer.apply(engine, planned, planned['confirmation_sha256'])
    with Session(engine) as db:
        assert not db.scalars(select(Program)).all()
        assert importer.existing_state(db, planned['original_rows']) == planned['original_rows']
    monkeypatch.setattr(pipeline, 'run_source', real_run)
    importer.apply(engine, planned, planned['confirmation_sha256'])
    importer.apply(engine, planned, planned['confirmation_sha256'])
    with Session(engine) as db:
        programmes = db.scalars(select(Program)).all()
        assert len(programmes) == 1
        assert programmes[0].publication_status == 'candidate'
        assert programmes[0].degree_level == 'masters'
        assert len(db.scalars(select(ProgramIdentifier)).all()) == 1
        assert importer.existing_state(db, planned['original_rows']) == planned['original_rows']
    engine.dispose()
