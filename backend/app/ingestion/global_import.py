"""Global, bounded Master's acquisition using the protected snapshot importer.

Target is a ceiling on new candidates, never an assertion of available supply.
Capture is network/file-only; plan is read-only; apply uses the existing atomic
backup-bound import and preserves all original database rows.
"""
import json
from collections import Counter
from pathlib import Path

from app.ingestion import program_import as importer
from app.ingestion.http import Fetcher
from app.ingestion.validate import validate_institution, validate_program

SOURCES = {
    'duo_rio_masters': ('https://onderwijsdata.duo.nl/api/3/action/package_show?id=ho_opleidingsoverzicht', 5000),
    'fr_monmaster': ('https://data.enseignementsup-recherche.gouv.fr/api/explore/v2.1/catalog/datasets/fr-esr-mon_master', 10000),
    'au_cricos_masters': ('https://data.gov.au/data/api/3/action/package_show?id=e5ae7059-bfa8-4fa4-a5c0-c13cf3520193', 50000),
}


def inventory(snapshot):
    """Count parsed unique source offerings, never API totals or institutions."""
    path, manifest = importer.load(snapshot)
    identities, invalid, raw_rows, reported_total = {}, set(), 0, None
    warnings = Counter()
    for request in manifest['requests']:
        payload = json.loads((path.parent/request['filename']).read_bytes())
        data = payload if manifest['source_key'] == 'fr_monmaster' else payload['result']
        raw_rows += len(data.get('results', data.get('records', [])))
        reported_total = data.get('total_count', data.get('total'))
    for batch in importer.batches(path):
        warnings.update(batch.warnings)
        for institution in batch.institutions:
            for programme in institution.programs:
                key = programme.external_key
                value = (institution.external_key, programme.title)
                if validate_institution(institution) or validate_program(programme):
                    invalid.add(key)
                if key in identities and identities[key] != value:
                    invalid.add(key)
                identities[key] = value
    # Raw rows must also agree: adapters may suppress repeated source IDs.
    conflicts = importer.source_identity_conflicts(snapshot)
    keys = set(identities) - invalid - conflicts
    return {'source':manifest['source_key'], 'source_version':manifest['source_version'],
            'parser_sha256':importer.code_hash(),
            'snapshot_sha256':importer.file_hash(path), 'raw_rows_retrieved':raw_rows,
            'source_reported_rows':reported_total,
            'enumeration_complete':reported_total is not None and raw_rows >= reported_total,
            'unique_valid_source_offerings':len(keys), 'invalid_or_conflicted':len(invalid | conflicts),
            'warnings':dict(warnings),
            'count_basis':'Source offering identifiers; not independently reviewed qualification families.'}


def capture_all(directory, target, source_keys, resume=False, audit=False):
    directory = Path(directory).resolve()
    directory.mkdir(parents=True, exist_ok=True)
    reports, failures = [], {}
    for key in source_keys:
        metadata_url, ceiling = SOURCES[key]
        metadata = directory/(key+'.metadata.json')
        snapshot = directory/key/'manifest.json'
        try:
            if audit:
                reports.append(inventory(snapshot))
                continue
            with Fetcher(user_agent='UniShortlist/1.0 (official programme metadata)', rps=0.5, max_workers=1) as fetcher:
                current_metadata = json.loads(fetcher.get(metadata_url).content)
            current_version = importer.source_version(key, current_metadata)
            if resume and metadata.exists() and importer.source_version(key, json.loads(metadata.read_bytes())) != current_version:
                raise ValueError('Source release changed; start a new snapshot instead of mixing pages')
            if not resume or not metadata.exists():
                metadata.write_text(json.dumps(current_metadata), encoding='utf-8')
            if not (resume and snapshot.exists()):
                importer.capture(key, snapshot.parent, metadata, limit=min(target, ceiling), pages=1000, resume=resume)
            else:
                binding = json.loads((snapshot.parent/'capture.json').read_text(encoding='utf-8'))
                if binding['limit'] != min(target, ceiling) or binding['code_sha256'] != importer.code_hash():
                    raise ValueError('Resume target or parser changed; use a new workspace')
            with Fetcher(user_agent='UniShortlist/1.0 (official programme metadata)', rps=0.5, max_workers=1) as fetcher:
                after = json.loads(fetcher.get(metadata_url).content)
            if importer.source_version(key, after) != current_version:
                snapshot.replace(snapshot.with_name('invalid-release-manifest.json'))
                raise ValueError('Source release changed during pagination; recapture in a new workspace')
            reports.append(inventory(snapshot))
        except Exception as exc:
            failures[key] = f'{type(exc).__name__}: {exc}'
    total = sum(r['unique_valid_source_offerings'] for r in reports)
    report = {'target':target, 'sources':reports, 'failures':failures,
              'unique_source_offerings_observed':total, 'shortfall':max(0, target-total),
              'target_observed':total >= target, 'database_imported':0,
              'notice':'Counts are country-disjoint source offerings, before database identity review. Historical FR 2025 coverage is not current admissions availability.'}
    (directory/'coverage.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    return report


def cap_plan(plan, target):
    remaining = target
    for source in plan['sources']:
        previous = set(source['programmes'])
        source['programmes'] = dict(sorted(source['programmes'].items())[:remaining])
        source['deferred_programmes'] = sorted(previous-set(source['programmes']))
        needed = {p['institution_key'] for p in source['programmes'].values()}
        source['institutions'] = {k:v for k,v in source['institutions'].items() if k in needed}
        remaining -= len(source['programmes'])
    plan['expected_programmes'] = target-remaining
    plan['expected_new_institutions'] = sum(not i['existing_university_id'] for s in plan['sources'] for i in s['institutions'].values())
    plan['target'] = target
    plan['confirmation_sha256'] = importer.digest({k:v for k,v in plan.items() if k != 'confirmation_sha256'})
    return plan


def command(args):
    if args.target <= 0:
        raise ValueError('--target must be positive')
    keys = args.source or list(SOURCES)
    if len(keys) != len(set(keys)):
        raise ValueError('Repeated source would inflate coverage')
    directory = Path(args.workspace).resolve()
    if args.phase in ('capture', 'audit'):
        report = capture_all(directory, args.target, keys, args.resume, audit=args.phase=='audit')
        print(json.dumps(report, indent=2))
        return 1 if report['failures'] else 0
    from sqlalchemy import create_engine, text
    from sqlalchemy.orm import Session
    from app.core.config import settings
    from app.db.safety import verify_development_target, verify_test_target, verify_recovery_target
    {'development':verify_development_target, 'test':verify_test_target,
     'recovery':verify_recovery_target}[args.database](settings.database_url)
    engine = create_engine(settings.database_url)
    plan_path = directory/'plan.json'
    try:
        if args.phase == 'plan':
            if not args.backup:
                raise ValueError('--backup is required for the protected import plan')
            with Session(engine) as db:
                db.execute(text('SET TRANSACTION READ ONLY'))
                plan = cap_plan(importer.plan(db, [directory/k/'manifest.json' for k in keys], args.backup), args.target)
            plan_path.write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding='utf-8')
            print(json.dumps({k:plan[k] for k in ('expected_programmes','target','confirmation_sha256')}, indent=2))
        else:
            plan = json.loads(plan_path.read_text(encoding='utf-8'))
            if plan.get('target') != args.target:
                raise ValueError('Target differs from the exact plan')
            print(json.dumps(importer.apply(engine, plan, args.confirm), indent=2))
    finally:
        engine.dispose()
    return 0


def add_parser(sub):
    p = sub.add_parser('global-import', help='capture, plan or apply official Masters candidates; target is a ceiling')
    p.add_argument('--target', type=int, default=50000)
    p.add_argument('--workspace', default='.ingestion_cache/global-masters')
    p.add_argument('--source', choices=sorted(SOURCES), action='append')
    p.add_argument('--resume', action='store_true')
    p.add_argument('--phase', choices=('capture','audit','plan','apply'), default='capture')
    p.add_argument('--database', choices=('development','test','recovery'), default='development')
    p.add_argument('--backup')
    p.add_argument('--confirm')
    p.set_defaults(fn=command)
