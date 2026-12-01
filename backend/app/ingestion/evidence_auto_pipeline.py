"""Evidence-first continuous pipeline for GradOrbit's existing review system.

    Approved source -> live evidence snapshot -> exact entity/page matching ->
    audited fact decision -> existing audited institution/programme review.

This module never invents programme records, expands a host permission, or directly
changes publication_status. It depends on the installed GradOrbit official crawler
and strict review services. A real-source match may still be ineligible for approval.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import fcntl
import json
import logging
import os
import re
import signal
import sys
import tempfile
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from html.parser import HTMLParser
from urllib.parse import urlsplit

import httpx
from sqlalchemy import select

from app.db.session import SessionLocal
from app.models import (FactRecord, FactVersion, InstitutionIdentifier, InstitutionReview,
                        Program, ProgramIdentifier, Source, SourceDocument, University)
from app.ingestion.official_site_crawler import (
    SiteFetcher, accepted_domains, ascii_words, safe_https, scan_university,
    university_home_name, source_for_university, registry_proof, scan_authority_rows,
    authority_rows,
)
from app.ingestion.review_retry_worker import (_admin_user, _active_admin,
    _refresh_permitted_due_sources, _run_all_queues)

LOG = logging.getLogger("gradorbit.evidence_pipeline")
ROR_ENDPOINT = "https://api.ror.org/v2/organizations/"
USER_AGENT = "GradOrbitOfficialEvidenceBot/1.1 (academic evidence directory; source attribution)"
SOURCE_POLICIES = frozenset({"permitted_fetch", "public_dataset", "licensed_api"})
STOP = False


def _stop(*_args):
    global STOP
    STOP = True


def normalize_name(value: str | None) -> str:
    return " ".join(ascii_words(value or ""))


def ror_id(value: object) -> str | None:
    """Only use canonical identifier syntax; never search ROR by a guessed name."""
    if not isinstance(value, str):
        return None
    match = re.fullmatch(r"(?:https://ror\.org/)?(0[a-z0-9]{8})", value.strip(), flags=re.I)
    return match.group(1).lower() if match else None


def ror_website(record: dict, expected_ror: str, university: University) -> str | None:
    """Require matching ROR ID, active status, name variant and ISO country."""
    if not isinstance(record, dict) or ror_id(record.get("id")) != expected_ror:
        return None
    if record.get("status") != "active":
        return None
    names = {normalize_name(v.get("value")) for v in (record.get("names") or [])
             if isinstance(v, dict) and isinstance(v.get("value"), str)}
    if normalize_name(university.canonical_name) not in names:
        return None
    locations = record.get("locations") or []
    country_codes = {str((item.get("geonames_details") or {}).get("country_code", "")).upper()
                     for item in locations if isinstance(item, dict)}
    if university.country_code.upper() not in country_codes:
        return None
    links = [str(v.get("value")) for v in (record.get("links") or [])
             if isinstance(v, dict) and v.get("type") == "website"]
    if len(links) != 1:
        return None
    return safe_https(links[0])


def _fetch_ror(value: str, client: httpx.Client) -> tuple[dict, bytes] | None:
    """Fixed API host, explicit content/size limits; no third-party redirects."""
    url = ROR_ENDPOINT + value
    try:
        with client.stream("GET", url, follow_redirects=False) as response:
            if response.status_code != 200 or "json" not in response.headers.get("content-type", "").lower():
                LOG.warning("ROR response rejected: id=%s http=%s", value, response.status_code)
                return None
            data, size = [], 0
            for part in response.iter_bytes():
                size += len(part)
                if size > 500_000:
                    raise ValueError("ROR response exceeded byte budget")
                data.append(part)
        raw = b"".join(data)
        record = json.loads(raw)
        return (record, raw) if isinstance(record, dict) else None
    except (httpx.HTTPError, ValueError) as exc:
        LOG.warning("ROR fetch unsuccessful: id=%s reason=%s", value, exc)
        return None


def accepted_ror(db, university: University) -> str | None:
    """An accepted, uniquely attributed ROR ID must already exist in PostgreSQL."""
    ids = {ror_id(v) for v in db.scalars(select(InstitutionIdentifier.identifier_value).where(
        InstitutionIdentifier.university_id == university.id,
        InstitutionIdentifier.namespace == "ror",
        InstitutionIdentifier.scope == "institution",
        InstitutionIdentifier.claim_status == "accepted")).all()}
    ids.discard(None)
    return next(iter(ids)) if len(ids) == 1 else None


def _host(url: str | None) -> str | None:
    clean = safe_https(url or "")
    return urlsplit(clean).hostname if clean else None


def _same_website_host(a: str | None, b: str | None) -> bool:
    """Allow only the commonplace www alias, not arbitrary sibling domains."""
    if not a or not b:
        return False
    return a.removeprefix("www.") == b.removeprefix("www.")


def _source_permits(db, host: str, university: University) -> bool:
    """Accept previously approved *university* access policies, not government hosts."""
    sources = db.scalars(select(Source).where(
        Source.enabled.is_(True), Source.source_type == "official_university",
        Source.allowed_use_policy.in_(tuple(SOURCE_POLICIES)))).all()
    name = normalize_name(university.canonical_name)
    for source in sources:
        if _host(source.base_url) != host:
            continue
        meta = source.metadata_json or {}
        if (str(meta.get("university_id") or "") == str(university.id)
                or normalize_name(source.owner_or_publisher) == name):
            return True
    return False


def _university_candidates(db, after: str | None, limit: int) -> list[University]:
    """Stable, resumable ID cursor; only universities with candidate programmes."""
    from sqlalchemy import exists
    import uuid
    query = select(University).where(exists(select(Program.id).where(
        Program.university_id == University.id,
        Program.is_active.is_(True), Program.publication_status == "candidate")))
    if after:
        query = query.where(University.id > uuid.UUID(after))
    return list(db.scalars(query.order_by(University.id).limit(limit)).all())


def _record_ror_snapshot(db, record: dict, raw: bytes, university: University, ror: str) -> None:
    """Archive the actual fetched ROR JSON as an independently attributed source."""
    from app.ingestion.persist import Counters, store_document
    from app.ingestion.types import SourceDoc
    marker = "ror_website_directory_v2"
    source = db.scalar(select(Source).where(Source.metadata_json["adapter_key"].astext == marker))
    if source is None:
        source = Source(name="Research Organization Registry — ROR v2 directory",
            base_url="https://api.ror.org/", source_type="licensed_aggregator", authority_tier=2,
            owner_or_publisher="Research Organization Registry", allowed_use_policy="public_dataset",
            enabled=True, license_notes="ROR metadata: CC0; attributed retrieval only",
            metadata_json={"adapter_key": marker, "purpose": "institution website corroboration"})
        db.add(source)
        db.flush()
    store_document(db, source, SourceDoc(url=ROR_ENDPOINT + ror, content=raw,
        document_type="json", title=str(record.get("id"))[:300], http_status=200), Counters())


def _candidate_fact(db, entity_type: str, entity_id, key: str) -> FactRecord | None:
    return db.scalar(select(FactRecord).where(
        FactRecord.entity_type == entity_type, FactRecord.entity_id == entity_id,
        FactRecord.fact_key == key,
        FactRecord.current_status.in_(("candidate", "in_review"))))


def _home_fact_from_live_document(db, version: FactVersion, host: str,
                                  live_url: str, live_content: bytes, observed_name: str) -> bool:
    """Candidate fact must be tied to this EXACT fetched document, not old metadata."""
    from app.models import FactEvidence, SourceDocument
    from app.ingestion.normalize import normalize_url
    content_hash = hashlib.sha256(live_content).hexdigest()
    rows = db.execute(select(FactEvidence, SourceDocument, Source)
        .join(SourceDocument, SourceDocument.id == FactEvidence.source_document_id)
        .join(Source, Source.id == SourceDocument.source_id)
        .where(FactEvidence.fact_version_id == version.id)).all()
    for evidence, doc, source in rows:
        if (str(evidence.supports_or_conflicts) != "supports"
                or str(doc.fetch_status) != "fetched"
                or doc.http_status != 200 or doc.content_hash != content_hash
                or normalize_url(doc.canonical_url) != normalize_url(live_url)
                or not doc.retrieved_at
                or not source.enabled or str(source.source_type) != "official_university"
                or str(source.allowed_use_policy) not in SOURCE_POLICIES
                or _host(source.base_url) != host
                or normalize_name(observed_name) not in normalize_name(evidence.evidence_excerpt)):
            continue
        return True
    return False


def _approve_home_facts(db, actor, uni: University, host: str, ror_link: str,
                        page: bytes, fetched_url: str, *, dry_run: bool) -> int:
    """Verify website/name only with independent accepted ROR and live same-name homepage.

    Both separate proofs are needed. Neither HTTP 200 alone nor a ROR name-domain
    suggestion alone is sufficient. The existing fact approval generates audit events.
    """
    from app.services.admin import approve_fact
    from app.ingestion.official_site_crawler import title_match
    observed = university_home_name(page, uni.canonical_name)
    if not observed or not title_match(uni.canonical_name, observed):
        return 0
    if not _same_website_host(_host(ror_link), host) or _host(fetched_url) != host:
        return 0
    # Only the canonical URL's host is projected. A redirect to a different host
    # must be rejected rather than silently changing website ownership.
    count = 0
    for key in ("official_name", "official_website_url"):
        fact = _candidate_fact(db, "university", uni.id, key)
        version = db.get(FactVersion, fact.current_version_id) if fact and fact.current_version_id else None
        if not version or not isinstance(version.value_json, dict):
            continue
        claimed = version.value_json.get("name" if key == "official_name" else "url")
        if (key == "official_name" and not title_match(observed, str(claimed))
                or key == "official_website_url" and _host(str(claimed)) != host):
            continue
        if not _home_fact_from_live_document(db, version, host, fetched_url, page, observed):
            continue
        if dry_run:
            count += 1
            continue
        try:
            with db.begin_nested():
                approve_fact(db, actor, fact.id, version.id,
                    ("Automatic independent ROR institutional identity and verified live "
                     f"official homepage corroboration; ROR {ror_link}; homepage {fetched_url}."), None)
            count += 1
        except Exception as exc:
            LOG.warning("University fact not eligible: %s %s: %s", uni.id, key, str(exc)[:130])
    return count


def individual_course_heading(body: bytes, expected: str) -> bool:
    """An individual offering, NOT an incidental H2 item on a catalogue page.

    Accept one unique H1 heading or a single Course JSON-LD name matching the
    full saved programme title. Catalogue pages with multiple course names fail.
    """
    from app.ingestion.official_site_crawler import OfficialHTML, schema_names, title_match
    class Headings(HTMLParser):
        def __init__(self):
            super().__init__(convert_charrefs=True)
            self.current = False
            self.parts = []
            self.h1s = []
            self.hidden = 0
        def handle_starttag(self, tag, attrs):
            if tag in ("script", "style", "noscript", "template"):
                self.hidden += 1
            if tag == "h1" and not self.hidden:
                self.current = True
                self.parts = []
        def handle_data(self, value):
            if self.current and not self.hidden:
                self.parts.append(value)
        def handle_endtag(self, tag):
            if tag in ("script", "style", "noscript", "template") and self.hidden:
                self.hidden -= 1
            if tag == "h1" and self.current:
                self.h1s.append(" ".join(" ".join(self.parts).split()))
                self.current = False
    raw = body.decode("utf-8", "replace")
    headings = Headings()
    headings.feed(raw)
    if len(headings.h1s) == 1 and title_match(expected, headings.h1s[0]):
        return True
    parsed = OfficialHTML()
    parsed.feed(raw)
    course_names = {normalize_name(n) for n in schema_names(parsed.schemas)}
    return len(course_names) == 1 and normalize_name(expected) in course_names


def _approve_programme_pages(db, actor, uni: University, *, dry_run: bool) -> int:
    """Audit approved individual pages only after institution/source identity checks."""
    from app.services.admin import approve_fact
    from app.services.program_evidence import supporting_program_page_evidence
    from app.services.source_urls import classify_program_url
    from app.ingestion.normalize import normalize_url
    from urllib.parse import urlsplit
    approved = db.scalar(select(InstitutionReview.id).where(
        InstitutionReview.university_id == uni.id, InstitutionReview.status == "approved"))
    if not approved or not _host(uni.official_website_url):
        return 0
    host = _host(uni.official_website_url)
    programmes = list(db.scalars(select(Program).where(
        Program.university_id == uni.id, Program.is_active.is_(True),
        Program.publication_status == "candidate")).all())
    count = 0
    fetcher = SiteFetcher()
    try:
        return _scan_approvable_programmes(db, actor, uni, programmes, host,
                                           fetcher=fetcher, dry_run=dry_run)
    finally:
        fetcher.close()


def _scan_approvable_programmes(db, actor, uni, programmes, host,
                                *, fetcher: SiteFetcher, dry_run: bool) -> int:
    from app.services.admin import approve_fact
    from app.services.program_evidence import supporting_program_page_evidence
    from app.services.source_urls import classify_program_url
    from app.ingestion.normalize import normalize_url
    from app.models import FactEvidence, SourceDocument
    count = 0
    for program in programmes:
        source_id = db.scalar(select(ProgramIdentifier.id).where(
            ProgramIdentifier.program_id == program.id,
            ProgramIdentifier.claim_status == "accepted"))
        if not source_id:
            continue
        fact = _candidate_fact(db, "program", program.id, "official_program_page_url")
        version = db.get(FactVersion, fact.current_version_id) if fact and fact.current_version_id else None
        value = version.value_json if version and isinstance(version.value_json, dict) else {}
        url = normalize_url(value.get("url"))
        if (not url or classify_program_url(url) != "unverified_candidate"
                or _host(url) != host or not supporting_program_page_evidence(db, program, version, url)):
            continue
        # Re-fetch at approval time. Exact matching in a programme's source
        # document alone could be a generic catalogue containing many H2 links.
        try:
            fetched_url, live_body, _ = fetcher.get(url, host)
        except Exception as exc:
            LOG.warning("Page live recheck failed: %s %s", url, str(exc)[:120])
            continue
        if fetched_url != url or not individual_course_heading(live_body, program.canonical_name):
            continue
        live_hash = hashlib.sha256(live_body).hexdigest()
        rows = db.execute(select(SourceDocument).join(FactEvidence,
            FactEvidence.source_document_id == SourceDocument.id)
            .where(FactEvidence.fact_version_id == version.id)).scalars().all()
        if not any(d.content_hash == live_hash and d.canonical_url == url for d in rows):
            continue
        if dry_run:
            count += 1
            continue
        try:
            with db.begin_nested():
                approve_fact(db, actor, fact.id, version.id,
                    ("Automatic official programme page verification: one exact live "
                     f"individual course heading at {url}; immutable document hash and "
                     "canonical institution identity corroborated."), None)
            count += 1
        except Exception as exc:
            LOG.warning("Programme page not eligible: %s %s", program.id, str(exc)[:130])
    return count


def _registry_identifier(url: str) -> str | None:
    """Extract ONLY an identifier present in an official supported registry URL."""
    from urllib.parse import parse_qs
    from app.services.source_urls import classify_program_url
    if classify_program_url(url) != "government_program_record":
        return None
    parts = urlsplit(url)
    if parts.hostname == "cricos.education.gov.au":
        return next((values[0] for key, values in parse_qs(parts.query).items()
                     if key.casefold() == "coursecode"), None)
    return parts.path.rstrip("/").rsplit("/", 1)[-1]


def _source_key_contains(identifier: str | None, external_key: str) -> bool:
    if not identifier or not external_key:
        return False
    return identifier.casefold() in external_key.casefold().replace("/", ":").split(":")


def _registry_cycle(db, actor, fetcher: SiteFetcher, *, after: str | None,
                    limit: int, dry_run: bool, auto_approve: bool) -> dict:
    """Fallback: check REAL saved regulator offering URLs with accepted source keys.

    Registry evidence is never relabelled as a university site. Only source-
    attributed, programme-specific records can become verified registry facts.
    """
    import uuid
    from app.ingestion.adapters.cricos import API as CRICOS_DATASTORE, RESOURCE_ID
    from urllib.parse import parse_qs
    from app.ingestion.persist import Counters, record_fact, store_document
    from app.ingestion.types import CandidateFact, SourceDoc
    from app.services.admin import approve_fact
    q = (select(ProgramIdentifier, Program, University, Source, SourceDocument)
         .join(Program, Program.id == ProgramIdentifier.program_id)
         .join(University, University.id == Program.university_id)
         .join(Source, Source.id == ProgramIdentifier.source_id)
         .join(SourceDocument, SourceDocument.id == ProgramIdentifier.source_document_id)
         .where(ProgramIdentifier.claim_status == "accepted", Program.is_active.is_(True),
                Program.publication_status == "candidate", Source.enabled.is_(True),
                Source.source_type.in_(("government", "regulator")),
                Source.allowed_use_policy.in_(tuple(SOURCE_POLICIES)),
                SourceDocument.source_id == Source.id,
                SourceDocument.fetch_status == "fetched"))
    if after:
        q = q.where(ProgramIdentifier.id > uuid.UUID(after))
    records = list(db.execute(q.order_by(ProgramIdentifier.id).limit(limit)).all())
    stats = Counter()
    for claim, program, uni, source, original in records:
        stats["checked"] += 1
        if (uni.external_identifiers or {}).get("demo_fixture"):
            stats["demo_skipped"] += 1
            continue
        url = safe_https(original.canonical_url)
        expected_host = _host(source.base_url)
        provider_code = None
        if claim.source_key == "au_cricos_masters":
            # Datastore pages identify many records. Use the same government
            # register's public detail route only for accepted course codes.
            match = re.fullmatch(r"au-cricos:course:([0-9]{6}[A-Z]|[0-9]{7})", claim.external_key)
            original_url = urlsplit(url or "")
            if (not match or expected_host != _host(CRICOS_DATASTORE)
                    or _host(url) != expected_host
                    or original_url.path != urlsplit(CRICOS_DATASTORE).path
                    or parse_qs(original_url.query).get("resource_id") != [RESOURCE_ID]):
                stats["invalid_cricos_source_binding"] += 1
                continue
            providers = list(db.scalars(select(InstitutionIdentifier.normalized_value).where(
                InstitutionIdentifier.university_id == uni.id,
                InstitutionIdentifier.source_id == source.id,
                InstitutionIdentifier.namespace == "cricos_provider_code",
                InstitutionIdentifier.claim_status == "accepted").distinct()))
            if len(providers) != 1 or not re.fullmatch(r"[0-9]{5}[a-z]", providers[0], re.I):
                stats["missing_unique_cricos_provider"] += 1
                continue
            provider_code = providers[0]
            expected_host = "cricos.education.gov.au"
            url = f"https://{expected_host}/course/coursedetails.aspx?coursecode={match.group(1)}"
        code = _registry_identifier(url) if url else None
        if (not url or not code or not _source_key_contains(code, claim.external_key)
                or _host(url) != expected_host):
            stats["not_programme_specific"] += 1
            continue
        host = _host(url)
        try:
            fetched_url, body, headers = fetcher.get(url, host)
            if fetched_url != url:
                stats["redirected"] += 1
                continue
            excerpt = registry_proof(body, program.canonical_name, uni.canonical_name, code)
            if not excerpt or (provider_code and not re.search(
                    rb"(?<![a-z0-9])" + provider_code.encode("ascii") + rb"(?![a-z0-9])",
                    body, re.I)):
                stats["not_correlated"] += 1
                continue
            stats["live_registry_matched"] += 1
            if dry_run:
                continue
            doc = store_document(db, source, SourceDoc(url=fetched_url, content=body,
                document_type="html", title=program.canonical_name[:300], http_status=200,
                etag=headers.get("etag"), last_modified=headers.get("last-modified")), Counters())
            outcome = record_fact(db, entity_type="program", entity_id=program.id,
                source=source, document=doc,
                fact=CandidateFact(fact_key="official_program_registry_url",
                    value={"url": fetched_url, "source_program_key": claim.external_key},
                    excerpt=excerpt, locator=fetched_url[:300], confidence=0.95,
                    extraction_method="official_government_live_registry"), counters=Counters())
            db.flush()
            if auto_approve and outcome != "review":
                fact = _candidate_fact(db, "program", program.id, "official_program_registry_url")
                if fact and fact.current_version_id:
                    try:
                        with db.begin_nested():
                            approve_fact(db, actor, fact.id, fact.current_version_id,
                                ("Automatic proof of a specific degree on an authorized live "
                                 f"government registry, with accepted source identifier {code}: {fetched_url}"), None)
                        stats["registry_facts_approved"] += 1
                    except Exception as exc:
                        LOG.warning("Government record not approved: %s %s", program.id, str(exc)[:120])
            db.commit()
        except Exception as exc:
            db.rollback()
            stats["fetch_or_verification_failed"] += 1
            LOG.warning("Government source unavailable: %s %s", url, str(exc)[:120])
    return {"next_cursor": str(records[-1][0].id) if len(records) == limit else None,
            "counts": dict(stats)}


def _load_csv(path: Path | None) -> set[str]:
    return accepted_domains(path) if path and path.exists() else set()


def _record_candidate(report_csv: Path | None, row: dict) -> None:
    if not report_csv:
        return
    report_csv.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = ("university_id", "university", "country", "ror_id", "domain", "fetch_permitted", "source")
    # Append only, with a reproducible, deterministic row ID. This file is for
    # an operator's crawl-permission review, not for programme identity proof.
    seen = set()
    if report_csv.exists():
        with report_csv.open(newline="", encoding="utf-8-sig") as inp:
            for old in csv.DictReader(inp):
                seen.add((old.get("university_id"), old.get("domain")))
    key = (row["university_id"], row["domain"])
    if key in seen:
        return
    with report_csv.open("a", newline="", encoding="utf-8") as out:
        writer = csv.DictWriter(out, fieldnames=fieldnames)
        if out.tell() == 0:
            writer.writeheader()
        writer.writerow({**row, "fetch_permitted": "no"})


def evidence_cycle(actor_id, *, domains: set[str], candidate_csv: Path | None,
                   limit: int, cursor: str | None, max_pages: int,
                   dry_run: bool, refresh_due: bool, enable_ror: bool,
                   authority_csv: Path | None = None,
                   registry_cursor: str | None = None, registry_limit: int = 10,
                   auto_approve: bool = False) -> dict:
    """One bounded discovery and approval cycle. Returns a resumable ID cursor."""
    stats = Counter()
    details = []
    registry_result = {"next_cursor": registry_cursor, "counts": {}}
    if refresh_due and not dry_run:
        try:
            stats["source_jobs"] = _refresh_permitted_due_sources(4)
        except Exception as exc:
            details.append({"source_refresh_error": str(exc)[:160]})
    with SessionLocal() as db:
        actor = _active_admin(db, actor_id)
        universities = _university_candidates(db, cursor, limit)
        next_id = str(universities[-1].id) if universities else cursor
        client = httpx.Client(timeout=15, follow_redirects=False, headers={"User-Agent": USER_AGENT})
        fetcher = SiteFetcher()
        try:
            for uni in universities:
                if STOP:
                    break
                stats["universities_checked"] += 1
                row = {"university_id": str(uni.id), "name": uni.canonical_name,
                       "country": uni.country_code}
                if (uni.external_identifiers or {}).get("demo_fixture"):
                    stats["demo_excluded"] += 1
                    continue
                ror_value = accepted_ror(db, uni)
                ror_link = None
                ror_raw = None
                ror_record = None
                if ror_value and enable_ror:
                    found = _fetch_ror(ror_value, client)
                    if found:
                        ror_record, ror_raw = found
                        ror_link = ror_website(ror_record, ror_value, uni)
                    if ror_link is None:
                        stats["ror_mismatch_or_missing"] += 1
                # Only the existing canonical website or an independently
                # ROR-corroborated site is eligible for crawling.
                canon_host = _host(uni.official_website_url)
                ror_host = _host(ror_link)
                if canon_host and ror_host and not _same_website_host(canon_host, ror_host):
                    stats["website_conflicts"] += 1
                    continue
                host = canon_host or ror_host
                if not host:
                    stats["no_authoritative_site"] += 1
                    continue
                if host not in domains and not _source_permits(db, host, uni):
                    stats["permission_needed"] += 1
                    _record_candidate(candidate_csv, {
                        "university_id": str(uni.id), "university": uni.canonical_name,
                        "country": uni.country_code, "ror_id": ror_value or "",
                        "domain": host, "source": "accepted ROR" if ror_host else "existing university record"})
                    continue
                programmes = list(db.scalars(select(Program).where(
                    Program.university_id == uni.id, Program.is_active.is_(True),
                    Program.publication_status == "candidate").order_by(Program.id)).all())
                # ROR acts as independent directory evidence, not as programme
                # validity proof. A university homepage still has to be fetched.
                try:
                    if ror_record is not None and ror_raw is not None and not dry_run:
                        _record_ror_snapshot(db, ror_record, ror_raw, uni, ror_value)
                        db.commit()
                    report = scan_university(db, fetcher, uni, programmes, host,
                                             commit=not dry_run, auto_verify=False,
                                             page_budget=max_pages)
                    stats["sites_scanned"] += 1
                    stats["live_pages_matched"] += int(report.get("matched", 0))
                    stats["facts_stored"] += int(report.get("facts_stored", 0))
                    if report.get("errors"):
                        details.append({**row, "warnings": report["errors"][:3]})
                    if ror_link and auto_approve:
                        try:
                            homepage_url, homepage_body, _ = fetcher.get(f"https://{host}/", host)
                            stats["home_facts_approved_or_eligible"] += _approve_home_facts(
                                db, actor, uni, host, ror_link, homepage_body,
                                homepage_url, dry_run=dry_run)
                            if not dry_run:
                                db.commit()
                        except Exception as exc:
                            db.rollback()
                            details.append({**row, "homepage_error": str(exc)[:140]})
                except Exception as exc:
                    db.rollback()
                    stats["site_errors"] += 1
                    details.append({**row, "error": str(exc)[:160]})
                # Fetched page fact remains pending until the university passes
                # the strict institution source and identifier approval rules.
                if not dry_run:
                    db.commit()
            if authority_csv and authority_csv.exists():
                # Explicitly permitted regulator links; the configured row is
                # only a pointer. The existing crawler fetches the live page and
                # requires title+institution+code corroboration before storage.
                configured = authority_rows(authority_csv)
                if configured:
                    ids = {row["program_id"] for row in configured}
                    import uuid
                    uuid_ids = []
                    for value in ids:
                        try: uuid_ids.append(uuid.UUID(value))
                        except ValueError: continue
                    programs = db.scalars(select(Program).where(Program.id.in_(uuid_ids))).all()
                    universities_by_id = {u.id: u for u in db.scalars(select(University).where(
                        University.id.in_([p.university_id for p in programs]))).all()}
                    program_index = {str(p.id): (p, universities_by_id[p.university_id])
                                     for p in programs if p.university_id in universities_by_id}
                    evidence = scan_authority_rows(db, fetcher, program_index, configured,
                                                    commit=not dry_run)
                    stats["registry_pages_matched"] += sum(int(bool(v.get("matched"))) for v in evidence)
                    stats["registry_facts_stored"] += sum(int(bool(v.get("stored"))) for v in evidence)
                    details.extend({"registry_evidence": r} for r in evidence if r.get("reason"))
            registry_result = _registry_cycle(db, actor, fetcher,
                after=registry_cursor, limit=registry_limit, dry_run=dry_run,
                auto_approve=auto_approve)
            stats.update(registry_result.get("counts", {}))
        finally:
            client.close()
            fetcher.close()
    return {"cursor": next_id, "end_of_pass": len(universities) < limit,
            "registry_cursor": registry_result.get("next_cursor"),
            "counts": dict(stats), "details": details[:40]}


def approve_page_facts(actor_id, *, dry_run: bool,
                       after: str | None = None, limit_universities: int = 100) -> dict:
    """Revisit candidate page facts after institution review, with a cursor.

    A blocked institution must not starve every later university forever.
    """
    import uuid
    count = 0
    universities = 0
    with SessionLocal() as db:
        actor = _active_admin(db, actor_id)
        # Only universities with a candidate programme-page fact, not the entire
        # directory. Stable ascending ID order keeps this bounded and repeatable.
        query = (select(University).join(Program, Program.university_id == University.id)
            .join(FactRecord, FactRecord.entity_id == Program.id)
            .where(FactRecord.entity_type == "program",
                   FactRecord.fact_key == "official_program_page_url",
                   FactRecord.current_status.in_(("candidate", "in_review")))
            .distinct())
        if after:
            query = query.where(University.id > uuid.UUID(after))
        rows = db.scalars(query.order_by(University.id).limit(limit_universities)).all()
        for uni in rows:
            universities += 1
            count += _approve_programme_pages(db, actor, uni, dry_run=dry_run)
            if not dry_run:
                db.commit()
    return {"universities": universities, "programme_page_facts_approved_or_eligible": count,
            "next_cursor": str(rows[-1].id) if len(rows) == limit_universities else None}


def _read_state(path: Path) -> dict:
    if not path.exists():
        return {"schema_version": 1, "cursor": None}
    obj = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(obj, dict) or obj.get("schema_version") != 1:
        raise ValueError("Invalid pipeline checkpoint; refusing silent reset")
    return obj


def _write_state(path: Path, obj: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".evidence-", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(obj, f, indent=2, sort_keys=True, ensure_ascii=False)
            f.write("\n"); f.flush(); os.fsync(f.fileno())
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def main(argv=None):
    parser = argparse.ArgumentParser(description="GradOrbit live official evidence + audited verification pipeline")
    parser.add_argument("--domains-csv", default="/state/grad_domains.csv")
    parser.add_argument("--authority-csv", default=None)
    parser.add_argument("--candidate-domains", default="/state/new-official-domains.csv")
    parser.add_argument("--state-file", default="/state/official-evidence-state.json")
    parser.add_argument("--admin-email", default=os.getenv("GRADORBIT_RETRY_ADMIN_EMAIL"))
    parser.add_argument("--limit-universities", type=int, default=10)
    parser.add_argument("--max-pages-per-university", type=int, default=12)
    parser.add_argument("--registry-limit", type=int, default=10)
    parser.add_argument("--repeat-minutes", type=int, default=0,
                        help="Run repeatedly; 0 means a single bounded cycle")
    parser.add_argument("--refresh-due", action="store_true")
    parser.add_argument("--no-ror", action="store_true",
                        help="Disable ROR API lookup for accepted institution ROR identifiers")
    parser.add_argument("--commit", action="store_true",
                        help="Store live source evidence; default is a read-only preview")
    parser.add_argument("--auto-approve", action="store_true",
                        help="Audited approval only for records meeting strict existing checks")
    parser.add_argument("--approve-queues", action="store_true",
                        help="Run existing strict audited approval across all review queues")
    args = parser.parse_args(argv)
    if not (1 <= args.limit_universities <= 100 and 1 <= args.max_pages_per_university <= 40
            and 1 <= args.registry_limit <= 100 and args.repeat_minutes >= 0):
        parser.error("Invalid request budgets")
    if args.auto_approve and not args.commit:
        parser.error("--auto-approve requires --commit")
    if args.approve_queues and not args.auto_approve:
        parser.error("--approve-queues requires --auto-approve")
    if args.approve_queues and args.repeat_minutes and args.repeat_minutes < 15:
        parser.error("Full-review cycles must be at least 15 minutes apart")
    actor_id = _admin_user(args.admin_email) if args.commit and args.auto_approve else None
    state_file = Path(args.state_file)
    lock_file = state_file.with_suffix(".lock")
    lock_file.parent.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    signal.signal(signal.SIGTERM, _stop)
    signal.signal(signal.SIGINT, _stop)
    with lock_file.open("a+") as lock:
        try:
            fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            parser.error("Another pipeline is running against this state file")
        while not STOP:
            state = _read_state(state_file)
            domains = _load_csv(Path(args.domains_csv) if args.domains_csv else None)
            # Preview mode only uses a local read-only service actor for resolving
            # universities; it never approves facts. No role is impersonated.
            if actor_id is None:
                # The actor is identified but never used to make changes unless
                # --commit --auto-approve are both explicitly present.
                actor_id = _admin_user(args.admin_email)
            result = evidence_cycle(actor_id, domains=domains,
                candidate_csv=Path(args.candidate_domains) if args.candidate_domains else None,
                limit=args.limit_universities, cursor=state.get("cursor"),
                max_pages=args.max_pages_per_university, dry_run=not args.commit,
                refresh_due=args.refresh_due, enable_ror=not args.no_ror,
                authority_csv=Path(args.authority_csv) if args.authority_csv else None,
                registry_cursor=state.get("registry_cursor"), registry_limit=args.registry_limit,
                auto_approve=args.auto_approve)
            if args.commit:
                state["schema_version"] = 1
                state["cursor"] = None if result["end_of_pass"] else result["cursor"]
                state["registry_cursor"] = result.get("registry_cursor")
                state["last_scan_at"] = datetime.now(timezone.utc).isoformat()
                state["last_scan"] = result
                _write_state(state_file, state)
            print(json.dumps({"scan":result, "commit":args.commit}, ensure_ascii=False), flush=True)
            if args.auto_approve:
                # First pass may establish an institution through the existing
                # audited policies. Then verify newly collected programme pages.
                # Finally, rerun programme publication if those facts changed.
                now = datetime.now(timezone.utc)
                prior = state.get("last_full_review_at")
                due = not prior or (now - datetime.fromisoformat(prior)).total_seconds() >= 6*3600
                new_facts = any(result["counts"].get(key, 0) for key in (
                    "facts_stored", "home_facts_approved_or_eligible", "registry_facts_approved"))
                if args.approve_queues and (due or new_facts):
                    first = _run_all_queues(actor_id, dry_run=not args.commit)
                    print(json.dumps({"initial_review":first}, default=str), flush=True)
                page = approve_page_facts(actor_id, dry_run=not args.commit,
                                          after=state.get("page_fact_cursor"))
                if args.commit:
                    state["page_fact_cursor"] = page["next_cursor"]
                    _write_state(state_file, state)
                print(json.dumps({"page_verification":page}), flush=True)
                if args.approve_queues and page["programme_page_facts_approved_or_eligible"]:
                    from app.services.review_automation_all import run_page as run_review_page
                    import uuid
                    cursor = None
                    published = 0
                    while True:
                        with SessionLocal() as db:
                            actor = _active_admin(db, actor_id)
                            row = run_review_page(db, actor, category="programme", cursor=cursor,
                                                  limit=25, dry_run=not args.commit)
                            if args.commit: db.commit()
                        published += row.get("approved", 0)
                        cursor = uuid.UUID(row["next_cursor"]) if row.get("has_more") and row.get("next_cursor") else None
                        if not cursor or STOP: break
                    print(json.dumps({"programme_recheck_published":published}), flush=True)
                if args.commit and args.approve_queues and (due or new_facts):
                    state["last_full_review_at"] = datetime.now(timezone.utc).isoformat()
                    _write_state(state_file, state)
            if not args.repeat_minutes:
                break
            for _ in range(args.repeat_minutes * 12):
                if STOP: break
                time.sleep(5)
    return 0


if __name__ == "__main__":
    sys.exit(main())
