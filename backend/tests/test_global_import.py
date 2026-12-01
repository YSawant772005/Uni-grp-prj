"""Offline tests; no database fixture and no live network requests."""
import json
from types import SimpleNamespace
from urllib.parse import parse_qs, urlparse

import httpx
import pytest

from app.ingestion.adapters.base import RunContext
from app.ingestion.adapters.cricos import CricosAdapter, FIELDS
from app.ingestion.global_import import cap_plan, inventory
from app.ingestion.http import Fetcher, HttpResult
from app.ingestion import program_import as importer


def row(**changes):
    # Identity fields from the official CRICOS row inspected 2026-10-25.
    return {'_id': 1, 'CRICOS Provider Code':'00002J',
            'Institution Name':'Macquarie University (Macquarie)',
            'CRICOS Course Code':'001396M', 'Course Name':'Master of Clinical Psychology',
            'Course Level':'Masters Degree (Coursework)', 'Expired':'No',
            'Dual Qualification':'No', **changes}


class Pages:
    def __init__(self, pages):
        self.pages, self.urls = pages, []
    def get(self, url, **kwargs):
        self.urls.append(url)
        return HttpResult(url, 200, json.dumps(self.pages.pop(0)).encode())


def payload(rows, total=None):
    return {'success':True, 'result':{'records':rows, 'total':len(rows) if total is None else total}}


def parse(rows):
    return list(CricosAdapter().iter_batches(RunContext(fetcher=Pages([payload(rows)]),
        max_records=50000, checkpoint={'bounded_bulk_snapshot':True})))


def test_exact_master_filter_and_candidate_evidence():
    batches = parse([row(), row(**{'Course Level':'Graduate Diploma'}), row(Expired='Yes'),
                     row(**{'Dual Qualification':'Yes'})])
    programmes = [p for b in batches for i in b.institutions for p in i.programs]
    assert len(programmes) == 1
    p = programmes[0]
    assert p.title == 'Master of Clinical Psychology'
    assert p.degree_level == 'masters'
    assert all(f.status == 'candidate' and f.locator for f in p.facts)
    assert {f.fact_key for f in p.facts} == {'program_title_as_reported','degree_level_as_reported'}
    assert p.official_url is None


def test_duplicate_locations_not_programmes():
    assert sum(len(i.programs) for b in parse([row(), row()]) for i in b.institutions) == 1


def test_numeric_cricos_course_codes_are_preserved():
    batches = parse([row(**{'CRICOS Course Code':'0100139', 'Course Name':'Master of Business Analytics'})])
    assert batches[0].institutions[0].programs[0].external_key == 'au-cricos:course:0100139'


@pytest.mark.parametrize('limit', [None, 0, -1, 50001])
def test_limits_fail_closed(limit):
    with pytest.raises(ValueError):
        list(CricosAdapter().iter_batches(RunContext(fetcher=Pages([]), max_records=limit)))


def test_requires_snapshot_workflow():
    with pytest.raises(ValueError, match='frozen'):
        list(CricosAdapter().iter_batches(RunContext(fetcher=Pages([]), max_records=5)))


def test_schema_drift_fails_closed():
    bad = row()
    del bad['Expired']
    with pytest.raises(ValueError, match='schema'):
        parse([bad])


def test_pagination_uses_returned_row_count():
    fetcher = Pages([payload([row()], 2), payload([row()], 2)])
    batches = list(CricosAdapter().iter_batches(RunContext(fetcher=fetcher, max_records=50000,
        checkpoint={'bounded_bulk_snapshot':True})))
    assert parse_qs(urlparse(fetcher.urls[1]).query)['offset'] == ['1']
    assert sum(len(i.programs) for b in batches for i in b.institutions) == 1


def test_page_budget_is_not_success():
    with pytest.raises(ValueError, match='budget'):
        list(CricosAdapter().iter_batches(RunContext(fetcher=Pages([payload([row()], 2)]),
            max_records=50000, max_pages=1, checkpoint={'bounded_bulk_snapshot':True})))


def test_retry_rate_limits(monkeypatch):
    calls, delays = [], []
    def handle(request):
        calls.append(request)
        return httpx.Response(429, headers={'Retry-After':'0'}) if len(calls)==1 else httpx.Response(200, json={})
    monkeypatch.setattr('app.ingestion.http.time.sleep', delays.append)
    with Fetcher(user_agent='test', rps=0) as fetcher:
        fetcher._client.close()
        fetcher._client = httpx.Client(transport=httpx.MockTransport(handle))
        assert fetcher.get('https://data.gov.au/test').attempts == 2
    assert delays == [0.0]


def test_retry_after_http_date(monkeypatch):
    from datetime import datetime, timedelta, timezone
    from email.utils import format_datetime
    delays = []
    monkeypatch.setattr('app.ingestion.http.time.sleep', delays.append)
    with Fetcher(user_agent='test', rps=0) as fetcher:
        fetcher._sleep(1, format_datetime(datetime.now(timezone.utc)+timedelta(seconds=30)))
    assert 28 <= delays[0] <= 30


def test_global_target_caps_new_additions():
    source = {'programmes':{'b':{'institution_key':'i'}, 'a':{'institution_key':'i'}},
              'institutions':{'i':{'existing_university_id':None}}}
    plan = cap_plan({'sources':[source]}, 1)
    assert list(source['programmes']) == ['a']
    assert source['deferred_programmes'] == ['b']
    assert plan['expected_programmes'] == 1
    assert plan['confirmation_sha256'] == importer.digest({k:v for k,v in plan.items() if k!='confirmation_sha256'})


def metadata():
    from app.ingestion.adapters.cricos import RESOURCE_ID
    return {'success':True, 'result':{'name':'cricos','license_id':'cc-by-2.5',
        'resources':[{'id':RESOURCE_ID,'last_modified':'2026-09-30T21:39:31'}]}}


def test_capture_resume_and_checksum(monkeypatch, tmp_path):
    class FakeFetcher(Pages):
        def __init__(self, **kwargs):super().__init__([payload([row()])])
        def __enter__(self):return self
        def __exit__(self, *args):pass
    monkeypatch.setattr(importer, 'Fetcher', FakeFetcher)
    meta = tmp_path/'meta.json'
    meta.write_text(json.dumps(metadata()))
    out = tmp_path/'snapshot'
    importer.capture('au_cricos_masters', out, meta, limit=50000, pages=10)
    class NoNetwork(FakeFetcher):
        def get(self, *args, **kwargs):raise AssertionError('resume must reuse receipt')
    monkeypatch.setattr(importer, 'Fetcher', NoNetwork)
    importer.capture('au_cricos_masters', out, meta, limit=50000, pages=10, resume=True)
    assert inventory(out/'manifest.json')['unique_valid_source_offerings'] == 1
    receipt = json.loads(next(out.glob('*.receipt.json')).read_text())
    (out/receipt['filename']).write_text('{}')
    with pytest.raises(ValueError, match='checksum'):
        importer.capture('au_cricos_masters', out, meta, limit=50000, pages=10, resume=True)


def test_raw_identity_conflict_is_not_counted(monkeypatch, tmp_path):
    content = json.dumps(payload([row(), row(**{'Course Name':'Conflicting test-only title'})])).encode()
    (tmp_path/'page.json').write_bytes(content)
    manifest = {'format':importer.VERSION, 'source_key':'au_cricos_masters',
        'requests':[{'filename':'page.json','sha256':importer.file_hash(tmp_path/'page.json')}]}
    path = tmp_path/'manifest.json'
    path.write_text(json.dumps(manifest))
    assert importer.source_identity_conflicts(path) == {'au-cricos:course:001396M'}
