"""Offline regression tests for safe UAL official programme-page evidence."""
from types import SimpleNamespace
from unittest.mock import patch

import pytest

from app.ingestion.adapters import ual
from app.ingestion.types import CandidateProgram


class FakeResponse:
    status = 200
    content = b'<html></html>'
    headers = {'content-type': 'text/html'}
    etag = None
    last_modified = None
    attempts = 1

    def text(self):
        return self.content.decode()


def test_official_page_fallback_stores_candidate_evidence_without_approving_it():
    program = CandidateProgram(external_key='ual:master:plan:7128',
        title='Máster en Laboratorio Avanzado de Química')
    page = SimpleNamespace(links=[], plan_bindings={'7128': 'var parameters = ["7128"]'},
        titles=[('Máster en Laboratorio Avanzado de Química', 'meta description/title')])
    with patch.object(ual, '_fetch_page', side_effect=[
        ('https://www.ual.es/estudios/masteres', FakeResponse(), SimpleNamespace(links=[])),
        ('https://www.ual.es/estudios/masteres/presentacion/7128', FakeResponse(), page)]):
        warnings = ual._page_documents(SimpleNamespace(offline=False), [program])
    assert not warnings
    assert len(program.documents) == 1
    fact = program.documents[0].facts[0]
    assert fact.fact_key == 'official_program_page_url'
    assert fact.status == 'candidate'  # reviewer approval is NEVER automatic
    assert fact.value['url'] == 'https://www.ual.es/estudios/masteres/presentacion/7128'


def test_mismatched_page_rejected_without_evidence():
    program = CandidateProgram(external_key='ual:master:plan:7128',
        title='Máster en Laboratorio Avanzado de Química')
    page = SimpleNamespace(links=[], plan_bindings={'9999': 'var parameters = ["9999"]'},
        titles=[(program.title, 'title')])
    with patch.object(ual, '_fetch_page', side_effect=[
        ('https://www.ual.es/estudios/masteres', FakeResponse(), SimpleNamespace(links=[])),
        ('https://www.ual.es/estudios/masteres/presentacion/7128', FakeResponse(), page)]):
        warnings = ual._page_documents(SimpleNamespace(offline=False), [program])
    assert warnings
    assert program.documents == []


def test_direct_urls_restrict_to_exact_official_domain_and_path():
    assert ual._permitted_url('https://www.ual.es/estudios/masteres/presentacion/7128', '7128')
    assert not ual._permitted_url('https://evil.example/estudios/masteres/presentacion/7128', '7128')
    assert not ual._permitted_url('https://www.ual.es/estudios/masteres/presentacion/9999', '7128')
    assert not ual._permitted_url('http://www.ual.es/estudios/masteres/presentacion/7128', '7128')


def test_explicit_plan_query_only_emits_selected_official_program():
    import json
    payload = {'planes': [
        {'cod_plan': '7128', 'nom_plan': 'Máster en Laboratorio Avanzado de Química',
         'interuni_sn': 'N', 'l_doble_sn': 'N', 'cod_rama': '1', 'nom_rama': 'Ciencias'},
        {'cod_plan': '7101', 'nom_plan': 'Máster en Comunicación Social',
         'interuni_sn': 'N', 'l_doble_sn': 'N', 'cod_rama': '2', 'nom_rama': 'Humanidades'},
    ]}
    response = FakeResponse()
    response.content = json.dumps(payload).encode()
    ctx = SimpleNamespace(fetcher=SimpleNamespace(get=lambda _: response), query='plan:7128',
        max_records=1, offline=False)
    with patch.object(ual, '_page_documents', return_value=[]):
        batches = list(ual.UalMastersAdapter().iter_batches(ctx))
    assert len(batches) == 1
    assert len(batches[0].institutions[0].programs) == 1
    assert batches[0].institutions[0].programs[0].external_key == 'ual:master:plan:7128'


def test_explicit_plan_query_rejects_arbitrary_urls():
    import json
    response = FakeResponse()
    response.content = json.dumps({'planes': []}).encode()
    ctx = SimpleNamespace(fetcher=SimpleNamespace(get=lambda _: response),
        query='https://evil.example/program', max_records=1, offline=False)
    with pytest.raises(ValueError, match='plan:NNNN'):
        list(ual.UalMastersAdapter().iter_batches(ctx))
