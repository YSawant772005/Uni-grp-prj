"""Batch pre-review of existing programme evidence; NEVER auto-publishes.

Run after approved source ingestion and the f8c2d7e4a19b migration:
    python -m app.ingestion.program_verification_cli --limit 200 --offset 0

This reviews only persisted source documents, not arbitrary external webpages.
"""
from __future__ import annotations

import argparse
import json
from collections import Counter

from sqlalchemy import select
from app.db.session import SessionLocal
from app.models import Program
from app.services.program_verification import check_one


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--limit', type=int, default=100,
                        help='Maximum records when --all is not supplied (default: 100)')
    parser.add_argument('--all', action='store_true',
                        help='Check all programmes in the selected status, in bounded batches; does not publish')
    parser.add_argument('--batch-size', type=int, default=100,
                        help='Commit interval for --all (1..200)')
    parser.add_argument('--offset', type=int, default=0)
    parser.add_argument('--status', choices=('candidate', 'published', 'hidden'), default='candidate')
    options = parser.parse_args()
    if options.limit < 1 or options.limit > 2000 or options.offset < 0:
        parser.error('--limit must be 1..2000 and --offset must be >= 0')
    if not 1 <= options.batch_size <= 200:
        parser.error('--batch-size must be 1..200')
    db = SessionLocal()
    processed = 0
    counters: Counter[str] = Counter()
    try:
        cursor = options.offset
        # Paginate IDs only; never materialize 11,000+ full programme rows at once.
        # The catalogue is not modified by this check, so stable ordering is sufficient.
        while True:
            take = options.batch_size if options.all else min(options.batch_size, options.limit - processed)
            if take <= 0:
                break
            ids = db.scalars(select(Program.id).where(
                Program.publication_status == options.status
            ).order_by(Program.created_at, Program.id)
                              .offset(cursor).limit(take)).all()
            if not ids:
                break
            for program_id in ids:
                result = check_one(db, program_id)
                processed += 1
                counters[result['status']] += 1
            db.commit()
            cursor += len(ids)
            print(f'Checked {processed} programme(s); last committed offset {cursor}', flush=True)
            if len(ids) < take:
                break
        print(json.dumps({'processed': processed, 'offset': options.offset,
                          'all': options.all, 'statuses': dict(counters),
                          'automatic_publications': 0}, indent=2))
        return 0
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


if __name__ == '__main__':
    raise SystemExit(main())
