"""Explicit MASS synthetic demo dataset for local QA only.

This is NOT an official university directory. Every institution and programme
created here is fictional, marked ``demo_fixture``/``synthetic``, uses
``example.invalid``-style notice text, and carries no verified facts, fees,
admission requirements, rankings or outcomes.

Run inside the API container (or via ``docker compose run --rm api``):

    python -m app.db.seed_mass_demo --dry-run
    python -m app.db.seed_mass_demo                    # 56,000 universities
    python -m app.db.seed_mass_demo --universities 10  # small smoke test
    python -m app.db.seed_mass_demo --rename            # realistic names for existing rows
    python -m app.db.seed_mass_demo --details           # varied fictional fees/amenities
    python -m app.db.seed_mass_demo --cleanup --yes     # remove this dataset

The default run creates one Master's programme for EVERY active study field
for EVERY generated university: 56,000 x 386 fields = 21,616,000 programmes.
It is resumable: reruns skip rows that already exist. Batches are committed
independently so an interrupted run can continue safely.
"""
from __future__ import annotations

import argparse
import json
from collections.abc import Callable

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.db.world_countries import WORLD_COUNTRIES
from app.services.demo_details import build_demo_details

DEFAULT_UNIVERSITIES = 56_000
MAX_UNIVERSITIES = 90_000
DEFAULT_BATCH_SIZE = 200

UNIVERSITY_SLUG_PREFIX = "demo-mass-university-"
PROGRAM_SLUG_PREFIX = "demo-mass-prog-"

DESCRIPTION = (
    "SYNTHETIC DEMO PROGRAMME for load/QA testing only. The institution is "
    "fictional; admissions, fees, recognition, rankings, outcomes and intake "
    "dates are not available and must not be inferred."
)

# Realistic-looking but entirely fictional institution names. The JSONB marker
# still identifies every row as synthetic; these names are for UI realism only.
NAME_PREFIXES = (
    "Alder", "Ashford", "Aurora", "Bayside", "Beacon", "Belmont", "Brighton",
    "Brookfield", "Cambridge", "Cascade", "Cedar", "Central", "Clarendon",
    "Copper", "Crest", "Eastwood", "Emerald", "Evergreen", "Fairfield",
    "Fairmont", "Fernwood", "Foxbridge", "Glenfield", "Harbor", "Hawthorne",
    "Highland", "Hillcrest", "Kingsbridge", "Lakefield", "Lakeside", "Lancaster",
    "Maple", "Marlow", "Meridian", "Moorfield", "Northbridge", "Northfield",
    "Oakwood", "Orchard", "Pacific", "Parkview", "Pinecrest", "Redwood",
    "Ridgeway", "Riverbank", "Riverside", "Rockford", "Rosewood", "Silverlake",
    "Southbank", "Springfield", "Stanton", "Stonebridge", "Summit", "Sunnyside",
    "Valley", "Westbridge", "Westfield", "Windsor", "Woodland",
)
INSTITUTION_TYPES = (
    "University", "Institute", "College", "University College",
    "Graduate Institute", "Academy",
)
# This catalogue gives every institution a wide range of fields. Use fictional
# place names rather than naming an entire institution after one discipline.
FICTIONAL_LOCATIONS = (
    "Westhaven", "Bridgewater", "Greenmere", "Roseford",
    "Eastmere", "Marshwick", "Silverford", "Elmstead",
    "Stoneridge", "Fairhaven", "Northwick", "Lakehaven",
    "Cedarford", "Pinehurst", "Brookhaven", "Springmere",
)


def demo_university_name(number: int, country_name: str) -> str:
    """Deterministic, realistic-looking, fully fictional institution name."""
    idx = number - 1
    prefix = NAME_PREFIXES[idx % len(NAME_PREFIXES)]
    kind = INSTITUTION_TYPES[(idx // len(NAME_PREFIXES)) % len(INSTITUTION_TYPES)]
    location = FICTIONAL_LOCATIONS[
        (idx // (len(NAME_PREFIXES) * len(INSTITUTION_TYPES))) % len(FICTIONAL_LOCATIONS)
    ]
    return f"{prefix} {kind} of {location}, {country_name}"


def _count(db: Session, sql: str) -> int:
    return int(db.scalar(text(sql)) or 0)


def mass_university_count(db: Session) -> int:
    return _count(db, f"SELECT count(*) FROM universities WHERE slug LIKE '{UNIVERSITY_SLUG_PREFIX}%'")


def mass_program_count(db: Session) -> int:
    return _count(db, f"SELECT count(*) FROM programs WHERE slug LIKE '{PROGRAM_SLUG_PREFIX}%'")


def field_count(db: Session) -> int:
    return _count(db, "SELECT count(*) FROM fields WHERE is_active = true")


def _prepare_temp_tables(db: Session, countries: int) -> None:
    db.execute(text("""
        CREATE TEMP TABLE IF NOT EXISTS demo_mass_countries (
            ordinal integer PRIMARY KEY,
            code text NOT NULL,
            name text NOT NULL
        ) ON COMMIT PRESERVE ROWS
    """))
    db.execute(text("""
        CREATE TEMP TABLE IF NOT EXISTS demo_mass_fields (
            ordinal integer PRIMARY KEY,
            id uuid NOT NULL,
            key text NOT NULL,
            display_name text NOT NULL
        ) ON COMMIT PRESERVE ROWS
    """))
    db.execute(text("""
        CREATE TEMP TABLE IF NOT EXISTS demo_mass_names (
            number integer PRIMARY KEY,
            name text NOT NULL
        ) ON COMMIT PRESERVE ROWS
    """))
    db.execute(text("DELETE FROM demo_mass_countries"))
    db.execute(text("DELETE FROM demo_mass_fields"))
    db.execute(text("DELETE FROM demo_mass_names"))
    db.execute(
        text("""
            INSERT INTO demo_mass_countries (ordinal, code, name)
            VALUES (:ordinal, :code, :name)
        """),
        [{"ordinal": i, "code": code, "name": name}
         for i, (code, name) in enumerate(WORLD_COUNTRIES[:countries], start=1)],
    )
    db.execute(text("""
        INSERT INTO demo_mass_fields (ordinal, id, key, display_name)
        SELECT row_number() OVER (ORDER BY key), id, key, display_name
        FROM fields
        WHERE is_active = true
    """))


def _ensure_partial_index(db: Session) -> None:
    db.execute(text(f"""
        CREATE UNIQUE INDEX IF NOT EXISTS uq_demo_mass_program_slug
        ON programs (slug) WHERE slug LIKE '{PROGRAM_SLUG_PREFIX}%'
    """))


def seed_target(
    db: Session,
    *,
    target: int = DEFAULT_UNIVERSITIES,
    batch_size: int = DEFAULT_BATCH_SIZE,
    dry_run: bool = False,
    report: Callable[[str], None] = print,
) -> dict[str, int]:
    if not 1 <= target <= MAX_UNIVERSITIES:
        raise ValueError(f"Target must be between 1 and {MAX_UNIVERSITIES}.")
    if not 1 <= batch_size <= 1000:
        raise ValueError("Batch size must be between 1 and 1000.")

    fields = field_count(db)
    if fields == 0:
        raise RuntimeError("Seed study fields first: no active fields were found.")
    existing_u = mass_university_count(db)
    existing_p = mass_program_count(db)

    if dry_run:
        remaining = max(0, target - existing_u)
        report(
            f"DRY RUN — {existing_u:,} mass demo universities, "
            f"{existing_p:,} mass demo programmes, {fields} active fields. "
            f"Running the default target ({target:,}) would create up to "
            f"{remaining * fields:,} additional programmes. No records changed."
        )
        return {
            "existing_universities": existing_u,
            "existing_programs": existing_p,
            "created_universities": 0,
            "created_programs": 0,
        }

    db.rollback()
    with db.begin():
        # Country reference rows must exist before university FKs.
        db.execute(text("""
            INSERT INTO countries (code, name)
            SELECT CAST(:code AS varchar(2)), CAST(:name AS varchar(120))
            WHERE NOT EXISTS (SELECT 1 FROM countries WHERE code = CAST(:code AS varchar(2)))
        """), [{"code": code, "name": name} for code, name in WORLD_COUNTRIES])
        _prepare_temp_tables(db, len(WORLD_COUNTRIES))
        _ensure_partial_index(db)

    created_u = created_p = 0
    for start in range(1, target + 1, batch_size):
        end = min(target, start + batch_size - 1)
        with db.begin():
            db.execute(text("DELETE FROM demo_mass_names"))
            db.execute(
                text("""
                    INSERT INTO demo_mass_names (number, name)
                    VALUES (CAST(:number AS integer), CAST(:name AS text))
                """),
                [
                    {
                        "number": n,
                        "name": demo_university_name(
                            n, WORLD_COUNTRIES[(n - 1) % len(WORLD_COUNTRIES)][1]
                        ),
                    }
                    for n in range(start, end + 1)
                ],
            )
            u_result = db.execute(text(f"""
                INSERT INTO universities
                    (id, canonical_name, slug, country_code, recognition_status, external_identifiers)
                SELECT
                    gen_random_uuid(),
                    left(nm.name, 250),
                    '{UNIVERSITY_SLUG_PREFIX}' || lpad(n::text, 6, '0'),
                    c.code,
                    'unknown',
                    jsonb_build_object(
                        'demo_fixture', true,
                        'synthetic', true,
                        'demo_series', 'mass-demo-v1',
                        'notice', 'FICTIONAL institution for QA only; not accredited or verified'
                    )
                FROM generate_series(CAST(:start AS integer), CAST(:end AS integer)) AS n
                JOIN demo_mass_countries c
                  ON c.ordinal = ((n - 1) % :country_count) + 1
                JOIN demo_mass_names nm ON nm.number = n
                ON CONFLICT (slug) DO NOTHING
            """), {"start": start, "end": end, "country_count": len(WORLD_COUNTRIES)})
            created_u += max(u_result.rowcount, 0)

            p_result = db.execute(text(f"""
                INSERT INTO programs
                    (id, university_id, country_code, canonical_name, slug,
                     degree_level, field_id, description, is_active, publication_status)
                SELECT
                    gen_random_uuid(),
                    u.id,
                    u.country_code,
                    left('Master of Science in ' || f.display_name || ' — SYNTHETIC DEMO', 250),
                    '{PROGRAM_SLUG_PREFIX}' || lpad(n::text, 6, '0') || '-' || f.key,
                    'masters',
                    f.id,
                    :description,
                    true,
                    'published'
                FROM generate_series(CAST(:start AS integer), CAST(:end AS integer)) AS n
                JOIN universities u
                  ON u.slug = '{UNIVERSITY_SLUG_PREFIX}' || lpad(n::text, 6, '0')
                CROSS JOIN demo_mass_fields f
                ON CONFLICT (slug) WHERE slug LIKE '{PROGRAM_SLUG_PREFIX}%' DO NOTHING
            """), {"start": start, "end": end, "description": DESCRIPTION})
            created_p += max(p_result.rowcount, 0)

        if end % 2000 == 0 or end == target:
            report(
                f"Processed {end:,}/{target:,} universities; "
                f"+{created_u:,} universities, +{created_p:,} programmes"
            )

    return {
        "existing_universities": existing_u,
        "existing_programs": existing_p,
        "created_universities": created_u,
        "created_programs": created_p,
    }


def rename_existing(
    db: Session,
    *,
    target: int = DEFAULT_UNIVERSITIES,
    batch_size: int = DEFAULT_BATCH_SIZE,
    report: Callable[[str], None] = print,
) -> dict[str, int]:
    """Give already-inserted mass demo universities realistic fictional names.

    Only rows in this generator's slug series are touched. Slugs, countries,
    programmes and all reference/fact data stay exactly as they are.
    """
    db.rollback()
    with db.begin():
        db.execute(text("""
            CREATE TEMP TABLE IF NOT EXISTS demo_mass_names (
                number integer PRIMARY KEY,
                name text NOT NULL
            ) ON COMMIT PRESERVE ROWS
        """))
        db.execute(text("DELETE FROM demo_mass_names"))
        insert = text("""
            INSERT INTO demo_mass_names (number, name)
            VALUES (CAST(:number AS integer), CAST(:name AS text))
        """)
        for start in range(1, target + 1, max(batch_size, 1)):
            end = min(target, start + max(batch_size, 1) - 1)
            db.execute(insert, [
                {
                    "number": n,
                    "name": demo_university_name(
                        n, WORLD_COUNTRIES[(n - 1) % len(WORLD_COUNTRIES)][1]
                    ),
                }
                for n in range(start, end + 1)
            ])
        result = db.execute(text(f"""
            UPDATE universities u
            SET canonical_name = left(nm.name, 250)
            FROM demo_mass_names nm
            WHERE u.slug = '{UNIVERSITY_SLUG_PREFIX}' || lpad(nm.number::text, 6, '0')
              AND u.external_identifiers->>'demo_fixture' = 'true'
              AND u.external_identifiers->>'synthetic' = 'true'
              AND u.canonical_name IS DISTINCT FROM left(nm.name, 250)
        """))
    renamed = max(result.rowcount, 0)
    report(f"Renamed {renamed:,} fictional universities to realistic names.")
    return {"renamed": renamed}


def apply_details(
    db: Session,
    *,
    target: int = DEFAULT_UNIVERSITIES,
    batch_size: int = DEFAULT_BATCH_SIZE,
    report: Callable[[str], None] = print,
) -> dict[str, int]:
    """Attach varied, clearly unverified demo fees and amenities to each college.

    Only this generator's slug series is touched. Existing marker fields are
    preserved by JSONB merge, and no real institution is modified.
    """
    db.rollback()
    updated = 0
    statement = text(f"""
        UPDATE universities
        SET external_identifiers = COALESCE(external_identifiers, '{{}}'::jsonb) || CAST(:details AS jsonb)
        WHERE slug = :slug
          AND slug LIKE '{UNIVERSITY_SLUG_PREFIX}%'
          AND external_identifiers->>'demo_fixture' = 'true'
    """)
    for start in range(1, target + 1, batch_size):
        end = min(target, start + batch_size - 1)
        params = []
        for number in range(start, end + 1):
            country_code = WORLD_COUNTRIES[(number - 1) % len(WORLD_COUNTRIES)][0]
            params.append({
                "slug": f"{UNIVERSITY_SLUG_PREFIX}{number:06d}",
                "details": json.dumps(build_demo_details(number, country_code)),
            })
        with db.begin():
            result = db.execute(statement, params)
            updated += max(result.rowcount, 0)
        if end % 5000 == 0 or end == target:
            report(f"Updated {end:,}/{target:,} demo universities; +{updated:,} detail records.")
    report(f"Added fictional fee/amenity details to {updated:,} universities.")
    return {"updated": updated}


def cleanup(db: Session, report: Callable[[str], None] = print) -> dict[str, int]:
    db.rollback()
    with db.begin():
        p = db.execute(text(f"DELETE FROM programs WHERE slug LIKE '{PROGRAM_SLUG_PREFIX}%'"))
        u = db.execute(text(f"DELETE FROM universities WHERE slug LIKE '{UNIVERSITY_SLUG_PREFIX}%'"))
    result = {"deleted_programs": max(p.rowcount, 0), "deleted_universities": max(u.rowcount, 0)}
    report(f"Removed {result['deleted_programs']:,} programmes and "
           f"{result['deleted_universities']:,} synthetic universities.")
    return result


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Generate a clearly fictional MASS demo catalogue (local QA only)."
    )
    parser.add_argument("--universities", type=int, default=DEFAULT_UNIVERSITIES,
                        help=f"Number of fictional universities (default {DEFAULT_UNIVERSITIES:,}).")
    parser.add_argument("--batch-size", type=int, default=DEFAULT_BATCH_SIZE,
                        help="Universities per committed batch (1-1000; default 200).")
    parser.add_argument("--dry-run", action="store_true", help="Report counts; write nothing.")
    parser.add_argument("--rename", action="store_true",
                        help="Rename existing mass demo universities to realistic fictional names.")
    parser.add_argument("--details", action="store_true",
                        help="Add varied fictional fees and amenities to existing demo universities.")
    parser.add_argument("--cleanup", action="store_true", help="Delete this mass demo dataset.")
    parser.add_argument("--yes", action="store_true", help="Required with --cleanup.")
    args = parser.parse_args()

    from app.core.config import settings
    if settings.is_production:
        parser.error("FICTIONAL MASS seeding is disabled in production.")
    if args.cleanup and not args.yes:
        parser.error("--cleanup requires --yes to confirm deletion.")
    if not 1 <= args.batch_size <= 1000:
        parser.error("--batch-size must be between 1 and 1000")

    from app.db.session import SessionLocal
    with SessionLocal() as db:
        if args.cleanup:
            result = cleanup(db)
        elif args.rename:
            result = rename_existing(db, target=args.universities,
                                     batch_size=args.batch_size)
        elif args.details:
            result = apply_details(db, target=args.universities,
                                   batch_size=args.batch_size)
        else:
            result = seed_target(db, target=args.universities,
                                 batch_size=args.batch_size, dry_run=args.dry_run)
            if not args.dry_run:
                print(f"FINISHED: {mass_university_count(db):,} mass demo universities, "
                      f"{mass_program_count(db):,} mass demo programmes.", flush=True)
    if not args.cleanup and not args.dry_run and not args.rename and not args.details:
        print(f"NEW: {result['created_universities']:,} universities, "
              f"{result['created_programs']:,} programmes.")
    print("ALL FICTIONAL. No verified institutions, degrees, fees or outcomes.")


if __name__ == "__main__":
    main()
