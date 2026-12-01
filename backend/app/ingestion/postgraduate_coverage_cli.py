"""Audited, read-only country/specialization coverage of *published* postgraduate programmes.

No new schools or programmes are generated. The 200-university number is an
aspirational per-country target and may be impossible for small countries.

Example:
    python -m app.ingestion.postgraduate_coverage_cli --target-universities 200 \
        --out /tmp/postgraduate_coverage.csv \
        --fields-out /tmp/postgraduate_fields.csv
"""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

from sqlalchemy import func, select, text

from app.models import Country, Field, Program, ProgramIdentifier
from app.services.catalog import POSTGRAD_LEVELS, institution_approved_clause


def _visible_conditions():
    return (Program.degree_level.in_(POSTGRAD_LEVELS),
            Program.is_active.is_(True),
            Program.publication_status == "published",
            institution_approved_clause())


def summarize_countries(countries, visible, backed_candidates, target):
    """Pure assembler; missing country data means zero verified programmes."""
    return [
        {
            "country_code": code,
            "country": name,
            "published_universities": int(visible.get(code, {}).get("university_count", 0)),
            "published_postgraduate_programmes": int(visible.get(code, {}).get("program_count", 0)),
            "verified_masters_programmes": int(visible.get(code, {}).get("masters", 0)),
            "verified_phd_programmes": int(visible.get(code, {}).get("phd", 0)),
            "published_specializations": int(visible.get(code, {}).get("field_count", 0)),
            "source_identified_unpublished_candidates": int(backed_candidates.get(code, 0)),
            "target_universities": target,
            "shortfall": max(0, target - int(visible.get(code, {}).get("university_count", 0))),
        }
        for code, name in countries
    ]


def fetch_coverage(db, country=None, target=200):
    countries_q = select(Country.code, Country.name).order_by(Country.name)
    if country:
        countries_q = countries_q.where(Country.code == country)
    countries = list(db.execute(countries_q))
    if country and not countries:
        raise ValueError(f"Unknown country code: {country}")

    public = _visible_conditions()
    q = (select(Program.country_code,
                func.count(func.distinct(Program.university_id)),
                func.count(Program.id),
                func.count(func.distinct(Program.field_id)))
         .where(*public).group_by(Program.country_code))
    counts = {country_code: {"university_count": universities, "program_count": programmes,
                             "field_count": fields}
              for country_code, universities, programmes, fields in db.execute(q)}
    degrees = db.execute(select(Program.country_code, Program.degree_level, func.count())
                         .where(*public).group_by(Program.country_code, Program.degree_level))
    for country_code, level, count in degrees:
        counts.setdefault(country_code, {})[str(level)] = count

    # Candidate count is a *pipeline queue*, not proof that the institution or
    # programme is recognized, currently enrolling, or eligible for publication.
    source_ids = select(ProgramIdentifier.program_id).where(
        ProgramIdentifier.claim_status == "accepted")
    candidates = dict(db.execute(select(Program.country_code, func.count())
                                 .where(Program.degree_level.in_(POSTGRAD_LEVELS),
                                        Program.publication_status == "candidate",
                                        Program.id.in_(source_ids))
                                 .group_by(Program.country_code)).all())

    fields_q = (select(Program.country_code, Program.degree_level,
                       Field.key, Field.display_name,
                       func.count(Program.id), func.count(func.distinct(Program.university_id)))
                .join(Field, Field.id == Program.field_id)
                .where(*public)
                .group_by(Program.country_code, Program.degree_level, Field.key, Field.display_name)
                .order_by(Program.country_code, Program.degree_level, Field.display_name))
    if country:
        fields_q = fields_q.where(Program.country_code == country)
    specializations = [
        {"country_code": c, "degree_level": str(level), "field_key": key,
         "field": name, "published_programmes": int(programmes),
         "published_universities": int(universities)}
        for c, level, key, name, programmes, universities in db.execute(fields_q)
    ]
    return summarize_countries(countries, counts, candidates, target), specializations


def write_csv(path, rows, fieldnames):
    output = Path(path)
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target-universities", type=int, default=200)
    parser.add_argument("--country", help="Optional ISO-3166 alpha-2 country, e.g. IN or US")
    parser.add_argument("--out", default="/tmp/gradorbit-country-coverage.csv")
    parser.add_argument("--fields-out", default="/tmp/gradorbit-specialization-coverage.csv")
    args = parser.parse_args(argv)
    if args.target_universities < 1:
        parser.error("--target-universities must be >= 1")
    country = args.country.strip().upper() if args.country else None
    if country and (len(country) != 2 or not country.isalpha()):
        parser.error("--country requires a two-letter country code")
    from app.db.session import SessionLocal
    with SessionLocal() as db:
        db.execute(text("SET TRANSACTION READ ONLY"))
        by_country, specializations = fetch_coverage(db, country=country,
                                                     target=args.target_universities)
    write_csv(args.out, by_country, [
        "country_code", "country", "published_universities",
        "published_postgraduate_programmes", "verified_masters_programmes",
        "verified_phd_programmes", "published_specializations",
        "source_identified_unpublished_candidates", "target_universities", "shortfall"])
    write_csv(args.fields_out, specializations, [
        "country_code", "degree_level", "field_key", "field",
        "published_programmes", "published_universities"])
    print(json.dumps({
        "countries_reported": len(by_country),
        "countries_below_target": sum(r["shortfall"] > 0 for r in by_country),
        "countries_meeting_target": sum(r["shortfall"] == 0 for r in by_country),
        "total_published_universities_by_country": sum(r["published_universities"] for r in by_country),
        "total_published_postgraduate_programmes": sum(r["published_postgraduate_programmes"] for r in by_country),
        "country_report": args.out, "field_report": args.fields_out,
        "note": "No demo, candidate, unapproved or undergraduate programmes counted as published. Numbers come from current PostgreSQL records; no data generated."},
        ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
