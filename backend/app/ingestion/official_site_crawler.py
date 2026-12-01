"""Crawl *configured and permitted* real university sites for named Master's pages.

No programme names, URLs, or evidence passages are hardcoded. Only actual HTTPS
responses can produce evidence. No fake/placeholder record is ever generated.

Run via ``python -m app.ingestion.official_site_crawler --help``.

Safety: denies private-network destinations (including redirects), enforces
robots.txt, limits page/body/sitemap budgets, requires explicit source policy,
and defaults to a non-mutating preview. Recorded facts start as candidates.
Verified page projection/auto-publication is entrusted to the existing audited
review system; no bulk SQL publication updates are used.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import html
import ipaddress
import json
import re
import socket
import sys
import time
import unicodedata
import xml.etree.ElementTree as ET
from collections import defaultdict
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlsplit, urlunsplit
from urllib.robotparser import RobotFileParser

import httpx
from sqlalchemy import select

from app.db.session import SessionLocal
from app.ingestion.persist import Counters, record_fact, store_document
from app.ingestion.types import CandidateFact, SourceDoc
from app.models import Program, ProgramIdentifier, Source, University

USER_AGENT = "GradOrbitOfficialEvidenceBot/1.0 (+source-attributed academic directory; respect robots)"
MAX_RESPONSE = 1_500_000
MAX_SITEMAP = 1_500_000
MAX_SITEMAP_LINKS = 3500
MAX_CANDIDATES_PER_PROGRAM = 8
MAX_DISCOVERY_LINKS = 400
MAX_HUB_FETCHES = 6
HUB_WORDS = frozenset({
    "master", "masters", "postgraduate", "graduate", "posgrado", "posgrado", "masteres",
    "studies", "study", "estudios", "programme", "programmes", "programa", "programas",
    "program", "course", "courses", "degree", "degrees", "titulaciones", "enseignement",
    "formations", "formation", "cursos", "academics", "catalogue", "catalogo", "catalogue",
})
PERMITTED_POLICIES = {"permitted_fetch", "licensed_api", "public_dataset"}


def ascii_words(text: str) -> list[str]:
    normalized = unicodedata.normalize("NFKD", text or "")
    return re.findall(r"[a-z0-9]+", "".join(c for c in normalized if not unicodedata.combining(c)).casefold())


def title_match(expected: str, observed: str) -> bool:
    """High-specificity equality; substring matching a catalogue is not proof."""
    a, b = ascii_words(expected), ascii_words(observed)
    return len(a) >= 3 and len("".join(a)) >= 15 and a == b


def safe_https(url: str, expected_host: str | None = None) -> str | None:
    try:
        parts = urlsplit(url.strip())
        host = (parts.hostname or "").lower().rstrip(".")
        if (parts.scheme != "https" or not host or parts.username or parts.password
                or parts.port not in (None, 443) or not re.fullmatch(r"[a-z0-9.-]+", host)
                or host in {"localhost", "localhost.localdomain"}
                or not ("." in host)):
            return None
        if expected_host and not (host == expected_host or host.endswith("." + expected_host)):
            return None
        try:
            ipaddress.ip_address(host)
            return None  # never fetch IP literals
        except ValueError:
            pass
        return urlunsplit(("https", host, parts.path or "/", parts.query, ""))
    except (ValueError, AttributeError):
        return None


def public_dns(host: str) -> bool:
    """Block local/reserved IP destinations. DNS rebinding should also be blocked at egress."""
    try:
        resolved = {v[4][0] for v in socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)}
        return bool(resolved) and all(ipaddress.ip_address(ip).is_global for ip in resolved)
    except (OSError, ValueError):
        return False


class OfficialHTML(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.ignore = 0
        self.capture: str | None = None
        self.parts: list[str] = []
        self.headings: list[str] = []
        self.links: list[str] = []
        self.title: list[str] = []
        self.schemas: list[str] = []

    def handle_starttag(self, tag, attrs):
        attr = dict(attrs)
        if tag in ("script", "style", "template", "noscript"):
            if tag == "script" and attr.get("type", "").lower() == "application/ld+json":
                self.capture = "schema"
            else:
                self.ignore += 1
        elif tag in ("h1", "h2"):
            self.capture = tag
        elif tag == "title":
            self.capture = "title"
        elif tag == "a" and attr.get("href"):
            self.links.append(attr["href"])
        if self.capture:
            self.parts = []

    def handle_endtag(self, tag):
        if tag in ("script", "style", "template", "noscript"):
            if tag == "script" and self.capture == "schema":
                self.schemas.append("".join(self.parts))
                self.capture, self.parts = None, []
            elif self.ignore:
                self.ignore -= 1
        elif tag == self.capture:
            value = html.unescape(" ".join("".join(self.parts).split()))
            if value:
                (self.title if tag == "title" else self.headings).append(value)
            self.capture, self.parts = None, []

    def handle_data(self, data):
        if self.capture:
            self.parts.append(data)


def schema_names(raw: list[str]) -> list[str]:
    names = []
    def walk(obj):
        if isinstance(obj, list):
            for el in obj: walk(el)
        elif isinstance(obj, dict):
            kind = obj.get("@type", "")
            if ("Course" in kind or "EducationalOccupationalProgram" in kind or
                    isinstance(kind, list) and any(v in ("Course", "EducationalOccupationalProgram") for v in kind)):
                name = obj.get("name")
                if isinstance(name, str): names.append(name)
            if "@graph" in obj: walk(obj["@graph"])
    for item in raw:
        try: walk(json.loads(item))
        except (ValueError, RecursionError): pass
    return names



def university_home_name(content: bytes, expected: str) -> str | None:
    """Exact observed university name, preferably an H1 or organization JSON-LD."""
    parser = OfficialHTML()
    parser.feed(content.decode("utf-8", "replace"))
    values = list(parser.headings)
    for raw in parser.schemas:
        try:
            payload = json.loads(raw)
        except (ValueError, RecursionError):
            continue
        stack = [payload]
        while stack:
            obj = stack.pop()
            if isinstance(obj, list):
                stack.extend(obj)
            elif isinstance(obj, dict):
                kind = obj.get("@type", "")
                accepted = {"CollegeOrUniversity", "EducationalOrganization", "Organization"}
                if (isinstance(kind, str) and kind in accepted or
                        isinstance(kind, list) and any(item in accepted for item in kind)):
                    if isinstance(obj.get("name"), str):
                        values.append(obj["name"])
                if "@graph" in obj: stack.append(obj["@graph"])
    return next((label for label in values if title_match(expected, label)), None)


def extract_evidence(content: bytes, expected_name: str, fetched_url: str) -> dict | None:
    parser = OfficialHTML()
    parser.feed(content.decode("utf-8", "replace"))
    # The exact degree title must appear in a prominent page heading or Course JSON-LD.
    matches = [name for name in parser.headings + schema_names(parser.schemas)
               if title_match(expected_name, name)]
    if not matches:
        return None
    chosen = matches[0]
    excerpt = chosen  # exact text observed on the page, not generated copy
    return {"page_title": chosen, "excerpt": excerpt[:500], "links": parser.links}


def sitemap_urls(xml: bytes) -> tuple[list[str], list[str]]:
    """Return page URL list and nested sitemap links from real sitemap XML."""
    try:
        root = ET.fromstring(xml)
    except ET.ParseError:
        return [], []
    tag = root.tag.rsplit("}", 1)[-1]
    urls = [element.text.strip() for element in root.iter()
            if element.tag.rsplit("}", 1)[-1] == "loc" and element.text]
    if tag == "sitemapindex":
        return [], urls[:MAX_SITEMAP_LINKS]
    if tag == "urlset":
        return urls[:MAX_SITEMAP_LINKS], []
    return [], []


def url_relevance(url: str, title: str) -> float:
    path = set(ascii_words(urlsplit(url).path))
    words = [w for w in ascii_words(title) if len(w) > 3 and w not in {"master", "masters", "degree", "universitario", "university", "estudios"}]
    if len(words) < 2:
        return 0.0
    return sum(w in path for w in words) / len(words)


class SiteFetcher:
    def __init__(self, delay: float = 2.0):
        self.client = httpx.Client(timeout=12, follow_redirects=False,
                                   headers={"User-Agent": USER_AGENT, "Accept": "text/html,application/xml;q=0.8"})
        self.delay = max(1.5, delay)
        self.next_request: dict[str, float] = {}
        self.robots: dict[str, RobotFileParser | None] = {}

    def close(self): self.client.close()

    def _get(self, url: str, host: str, max_bytes: int = MAX_RESPONSE):
        current = safe_https(url, host)
        if not current:
            raise ValueError("unsafe or out-of-domain URL")
        for _ in range(3):
            dest = urlsplit(current).hostname
            if not public_dns(dest): raise ValueError("non-public destination rejected")
            now = time.monotonic()
            wait = self.next_request.get(dest, 0) - now
            if wait > 0: time.sleep(wait)
            self.next_request[dest] = time.monotonic() + self.delay
            with self.client.stream("GET", current) as res:
                if res.status_code in (301, 302, 303, 307, 308):
                    nxt = safe_https(urljoin(current, res.headers.get("location", "")), host)
                    if not nxt: raise ValueError("external/unsafe redirect")
                    robots = self.robots.get(host)
                    if robots is not None and not robots.can_fetch(USER_AGENT, nxt):
                        raise ValueError("redirect target disallowed by robots policy")
                    current = nxt
                    continue
                if res.status_code != 200: raise ValueError(f"HTTP {res.status_code}")
                content_type = res.headers.get("content-type", "").lower()
                if not ("html" in content_type or "xml" in content_type or "text/plain" in content_type):
                    raise ValueError("unsupported response media type")
                chunks, length = [], 0
                for part in res.iter_bytes():
                    length += len(part)
                    if length > max_bytes: raise ValueError("response exceeds byte budget")
                    chunks.append(part)
                return current, b"".join(chunks), dict(res.headers)
        raise ValueError("too many redirects")

    def allowed(self, url: str, host: str) -> bool:
        if host not in self.robots:
            robots = RobotFileParser()
            try:
                _, txt, _ = self._get(f"https://{host}/robots.txt", host, 100_000)
                robots.parse(txt.decode("utf-8", "replace").splitlines())
                self.robots[host] = robots
            except ValueError as exc:
                # A missing robots.txt can be treated as unrestricted; errors are NOT.
                self.robots[host] = RobotFileParser() if "HTTP 404" in str(exc) else None
                if self.robots[host] is not None:
                    self.robots[host].parse([])
        obj = self.robots[host]
        return obj is not None and obj.can_fetch(USER_AGENT, url)

    def get(self, url: str, host: str, max_bytes: int = MAX_RESPONSE):
        if not self.allowed(url, host): raise ValueError("robots policy disallows or unavailable")
        return self._get(url, host, max_bytes)


def paths_to_try(fetcher: SiteFetcher, host: str, programs: list[Program], budget: int,
                 *, homepage_html: bytes | None = None):
    """Real URLs only: existing programme links, robots-authorized sitemaps, and page links."""
    found = set()
    direct = set()
    discovered: dict[str, int] = {}
    for p in programs:
        u = safe_https(p.official_program_url or "", host)
        if u:
            found.add(u)
            direct.add(u)
    try:
        sitemap = f"https://{host}/sitemap.xml"
        if fetcher.allowed(sitemap, host):
            _, body, _ = fetcher.get(sitemap, host, MAX_SITEMAP)
            urls, children = sitemap_urls(body)
            for child in children[:3]:
                child = safe_https(child, host)
                if child and fetcher.allowed(child, host):
                    try:
                        _, child_body, _ = fetcher.get(child, host, MAX_SITEMAP)
                        page_urls, _ = sitemap_urls(child_body)
                        urls.extend(page_urls)
                    except ValueError: pass
            for u in urls:
                clean = safe_https(u, host)
                if clean: found.add(clean)
    except ValueError:
        pass
    # Fallback: real university navigation and programme catalogue links, not
    # guessed slugs, fabricated paths, or a search-engine scrape.
    for index, url in enumerate(linked_site_paths(fetcher, host, programs,
                                 max_hubs=min(MAX_HUB_FETCHES, max(1, budget // 2)),
                                 initial_html=homepage_html)):
        found.add(url)
        discovered[url] = -index
    # Pages most likely to describe one programme are preferred; never invent slugs.
    ranked = sorted(found, key=lambda u: (
        u in direct,
        max((url_relevance(u, p.canonical_name) for p in programs), default=0),
        u in discovered,
        discovered.get(u, -100_000)), reverse=True)
    return ranked[:budget]


class LinkLabels(HTMLParser):
    """Extract anchors actually present in a fetched university document."""
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.links: list[tuple[str, str]] = []
        self.href: str | None = None
        self.label: list[str] = []
    def handle_starttag(self, tag, attrs):
        if tag == 'a':
            self.href = dict(attrs).get('href')
            self.label = []
    def handle_data(self, data):
        if self.href is not None:
            self.label.append(data)
    def handle_endtag(self, tag):
        if tag == 'a':
            if self.href:
                self.links.append((self.href, ' '.join(''.join(self.label).split())))
            self.href = None
            self.label = []


def link_title_score(label: str, programs: list[Program]) -> float:
    """Programme title in a real anchor is stronger than a guessed URL token."""
    label_words = set(ascii_words(label))
    if not label_words:
        return 0.0
    return max((sum(word in label_words for word in ascii_words(p.canonical_name)) /
                max(len(ascii_words(p.canonical_name)), 1)
                for p in programs), default=0.0)


def linked_site_paths(fetcher: SiteFetcher, host: str, programs: list[Program],
                      *, max_hubs: int = MAX_HUB_FETCHES, max_links: int = MAX_DISCOVERY_LINKS,
                      initial_html: bytes | None = None) -> list[str]:
    """Discover real URLs by following university links; never guess URL slugs.

    Pages are crawled only on the permission-approved official host, with a
    bounded depth and request budget. The exact programme heading still has to
    match before an evidence fact is created. Even an exact path match alone is
    insufficient proof.
    """
    root = f"https://{host}/"
    frontier: list[tuple[str, int]] = [(root, 0)]
    fetched: set[str] = set()
    links: dict[str, float] = {}
    hubs = 0
    while frontier and hubs < max_hubs and len(links) < max_links:
        page, depth = frontier.pop(0)
        if page in fetched:
            continue
        fetched.add(page)
        try:
            if page == root and initial_html is not None:
                body = initial_html
            else:
                _, body, _ = fetcher.get(page, host)
            hubs += 1
            parsed = LinkLabels()
            parsed.feed(body.decode('utf-8', 'replace'))
            for href, label in parsed.links[:max_links]:
                u = safe_https(urljoin(page, href), host)
                if not u or u in links or len(links) >= max_links:
                    continue
                links[u] = max(links.get(u, 0), link_title_score(label, programs))
                path_words = set(ascii_words(urlsplit(u).path))
                # Follow catalogue hubs, not unrelated marketing or staff pages.
                if depth < 2 and path_words.intersection(HUB_WORDS) and u not in fetched:
                    frontier.append((u, depth + 1))
        except (ValueError, httpx.HTTPError):
            continue
    # Return discovered links in stable order. All candidates will still be
    # separately fetched and matched against the actual programme title.
    return sorted(links, key=lambda u: (-links[u], u))


def registry_proof(content: bytes, program_name: str, university_name: str,
                   expected_code: str | None = None) -> str | None:
    """Match independent government/accreditor evidence against observed text.

    This establishes a *candidate registry statement*, NOT a current university
    programme page or an admissions guarantee. Require precise co-occurrence
    of the expected programme and institution; optionally require a degree code.
    """
    class VisibleText(HTMLParser):
        def __init__(self):
            super().__init__(convert_charrefs=True)
            self.hidden = 0
            self.words = []
        def handle_starttag(self, tag, attrs):
            if tag in ('script','style','template','noscript'):
                self.hidden += 1
        def handle_endtag(self, tag):
            if tag in ('script','style','template','noscript') and self.hidden:
                self.hidden -= 1
        def handle_data(self, data):
            if not self.hidden:
                self.words.append(data)
    parsed = VisibleText()
    parsed.feed(content.decode('utf-8','replace'))
    visible = ' '.join(' '.join(parsed.words).split())
    canon = ' '.join(ascii_words(visible))
    program = ' '.join(ascii_words(program_name))
    institution = ' '.join(ascii_words(university_name))
    if len(program) < 18 or len(institution) < 8:
        return None
    if not (re.search(r'(?<!\w)' + re.escape(program) + r'(?!\w)', canon) and
            re.search(r'(?<!\w)' + re.escape(institution) + r'(?!\w)', canon)):
        return None
    if expected_code and not re.search(r'(?<!\w)' + re.escape(' '.join(ascii_words(expected_code))) + r'(?!\w)', canon):
        return None
    # A long registry search result can mention both strings in unrelated rows.
    # Require close proximity, or do not make even a candidate recognition claim.
    title_at = canon.find(program)
    institution_at = canon.find(institution)
    if abs(title_at - institution_at) > 450:
        return None
    # No invented quotation; the excerpt is the actual visible source text.
    raw_words = visible.split()
    # Save an actual short excerpt from the live page; never invent wording.
    for i in range(len(raw_words)):
        sample = ' '.join(raw_words[i:i + 100])
        sample_normalized = ' '.join(ascii_words(sample))
        if program in sample_normalized and institution in sample_normalized:
            return sample[:500]
    return None


def authority_rows(path: Path | None) -> list[dict[str, str]]:
    """Read explicitly permission-confirmed government/regulator URL records.

    Rows are pointers, not evidence. A row is never enough to verify anything:
    a live HTTPS response must match both programme and university text.
    """
    if path is None:
        return []
    rows = []
    with path.open(encoding='utf-8-sig', newline='') as stream:
        for row in csv.DictReader(stream):
            if row.get('fetch_permitted', '').strip().lower() != 'yes':
                continue
            if row.get('source_type', '').strip().lower() not in ('government', 'regulator'):
                continue
            domain = row.get('domain', '').strip().lower()
            url = safe_https(row.get('url', ''), domain)
            if not url or not row.get('program_id') or not row.get('authority_name'):
                continue
            rows.append({**row, 'url': url, 'domain': domain})
    return rows


def source_for_authority(db, domain: str, publisher: str, kind: str) -> Source:
    """Retain independent provenance instead of relabelling a regulator as a university."""
    marker = f"official_authority:{domain}:{kind}"
    src = db.scalar(select(Source).where(Source.metadata_json['adapter_key'].astext == marker))
    if src is None:
        src = Source(name=(f"Official {kind} evidence - {publisher}")[:200],
            base_url=f"https://{domain}/", source_type=kind, authority_tier=1,
            owner_or_publisher=publisher[:200], allowed_use_policy='permitted_fetch', enabled=True,
            rate_limit_notes='Operator-authorized, bounded fetch; robots.txt required',
            metadata_json={'adapter_key': marker, 'origin': 'configured_authority_url', 'domain': domain})
        db.add(src)
        db.flush()
    return src


def scan_authority_rows(db, fetcher: SiteFetcher, programs_by_id: dict[str, tuple[Program, University]],
                        rows: list[dict[str, str]], *, commit: bool) -> list[dict]:
    reports = []
    for row in rows:
        program_entry = programs_by_id.get(row['program_id'])
        info = {'program_id':row['program_id'], 'url':row['url'], 'matched':False, 'stored':False}
        if not program_entry:
            info['reason'] = 'program not found in candidate database'
            reports.append(info)
            continue
        programme, uni = program_entry
        try:
            url, body, headers = fetcher.get(row['url'], row['domain'])
            excerpt = registry_proof(body, programme.canonical_name, uni.canonical_name,
                                     row.get('degree_code') or None)
            if not excerpt:
                info['reason'] = 'programme/university/degree code not jointly supported by live page'
            else:
                info['matched'] = True
                if commit:
                    src = source_for_authority(db, row['domain'], row['authority_name'], row['source_type'])
                    doc = store_document(db, src, SourceDoc(url=url, content=body,
                        document_type='html', title=programme.canonical_name[:300], http_status=200,
                        etag=headers.get('etag'), last_modified=headers.get('last-modified')), Counters())
                    # A government registration is *not* an institutional page,
                    # so it cannot fill the official_program_page_url requirement.
                    record_fact(db, entity_type='program', entity_id=programme.id, source=src, document=doc,
                        fact=CandidateFact(fact_key='official_degree_registry_evidence_url',
                            value={'url':url, 'publisher':row['authority_name'],
                                   'degree_code':row.get('degree_code') or None},
                            excerpt=excerpt, locator=url[:300], confidence=0.95,
                            extraction_method='official_authority_live_page_crosscheck'), counters=Counters())
                    db.commit()
                    info['stored'] = True
        except Exception as exc:
            db.rollback()
            info['reason'] = str(exc)[:160]
        reports.append(info)
    return reports


def accepted_domains(path: Path) -> set[str]:
    """Domains explicitly approved for automated retrieval by source operators."""
    hosts = set()
    with path.open(encoding="utf-8-sig", newline="") as stream:
        for row in csv.DictReader(stream):
            host = (row.get("domain") or "").strip().lower()
            if (row.get("fetch_permitted") or "").strip().lower() != "yes":
                continue
            if safe_https(f"https://{host}/", host): hosts.add(host)
    return hosts


def source_for_university(db, university: University, host: str) -> Source:
    # Create one source per university. A permission grant is required in CSV,
    # never inferred from the site's mere accessibility or HTTP 200 response.
    marker = f"official_website:{university.id}"
    source = db.scalar(select(Source).where(Source.metadata_json["adapter_key"].astext == marker))
    if source is None:
        source = Source(name=(f"Official university web pages — {university.canonical_name}")[:200],
            base_url=f"https://{host}/", source_type="official_university",
            authority_tier=1, owner_or_publisher=university.canonical_name[:200],
            allowed_use_policy="permitted_fetch", enabled=True,
            rate_limit_notes="Robots-respecting, bounded official-site crawling; max 0.5 req/s per worker",
            license_notes="Links and short evidence excerpts only; source operator confirmed fetch permission",
            metadata_json={"adapter_key":marker, "university_id":str(university.id),
                           "origin":"operator_approved_official_domain", "domain":host})
        db.add(source)
        db.flush()
    return source


def scan_university(db, fetcher: SiteFetcher, university: University, programs: list[Program],
                    host: str, *, commit: bool, auto_verify: bool, admin_user=None,
                    page_budget: int = 12) -> dict:
    stats = {"university": university.canonical_name, "programmes": len(programs),
             "pages_fetched": 0, "matched": 0, "facts_stored": 0, "auto_verified": 0,
             "errors": []}
    home_bytes = None
    # The homepage can support university name and website evidence, but only
    # when it actually names the same institution. This is not automatic identity
    # matching and does not invent an authoritative identifier.
    try:
        home_url, home_bytes, home_headers = fetcher.get(f"https://{host}/", host)
        observed_name = university_home_name(home_bytes, university.canonical_name)
        if observed_name and commit:
            source = source_for_university(db, university, host)
            home_doc = store_document(db, source, SourceDoc(url=home_url, content=home_bytes,
                document_type="html", title=observed_name[:300], http_status=200,
                etag=home_headers.get("etag"), last_modified=home_headers.get("last-modified")), Counters())
            for key, value in (("official_name", {"name": observed_name}),
                               ("official_website_url", {"url": home_url})):
                record_fact(db, entity_type="university", entity_id=university.id,
                    source=source, document=home_doc,
                    fact=CandidateFact(fact_key=key, value=value, excerpt=observed_name,
                        locator=home_url[:300], confidence=0.95,
                        extraction_method="official_homepage_exact_name"), counters=Counters())
                stats["facts_stored"] += 1
            db.commit()
    except Exception as exc:
        db.rollback()
        stats["errors"].append("university homepage: " + str(exc)[:140])
    candidates = paths_to_try(fetcher, host, programs, page_budget, homepage_html=home_bytes)
    if not candidates:
        stats["errors"].append("no direct programme URLs or sitemap candidates found")
        return stats
    for page in candidates:
        try:
            url, body, headers = fetcher.get(page, host)
            stats["pages_fetched"] += 1
            matches = [(program, proof) for program in programs
                       if (proof := extract_evidence(body, program.canonical_name, url))]
            if len(matches) != 1:
                if len(matches) > 1: stats["errors"].append("ambiguous programme heading: " + url)
                continue
            program, proof = matches[0]
            stats["matched"] += 1
            if not commit: continue
            source = source_for_university(db, university, host)
            document = store_document(db, source, SourceDoc(url=url, content=body,
                document_type="html", title=proof["page_title"][:300], http_status=200,
                etag=headers.get("etag"), last_modified=headers.get("last-modified")), Counters())
            fact = CandidateFact(fact_key="official_program_page_url", value={"url":url,
                "page_title":proof["page_title"]}, excerpt=proof["excerpt"], locator=url[:300],
                confidence=0.95, extraction_method="official_page_exact_heading")
            outcome = record_fact(db, entity_type="program", entity_id=program.id,
                                  source=source, document=document, fact=fact, counters=Counters())
            if outcome != "review": stats["facts_stored"] += 1
            # Optional machine verification requires an approved institution and a
            # pre-existing accepted catalogue identity; it is NOT merely HTTP 200.
            if auto_verify and admin_user is not None and outcome != "review":
                from app.models import FactRecord, InstitutionReview
                from app.services.admin import approve_fact
                institution = db.scalar(select(InstitutionReview).where(
                    InstitutionReview.university_id == university.id,
                    InstitutionReview.status == "approved"))
                claim = db.scalar(select(ProgramIdentifier.id).where(
                    ProgramIdentifier.program_id == program.id,
                    ProgramIdentifier.claim_status == "accepted"))
                record = db.scalar(select(FactRecord).where(
                    FactRecord.entity_type == "program", FactRecord.entity_id == program.id,
                    FactRecord.fact_key == "official_program_page_url"))
                if institution is not None and claim is not None and record is not None and str(record.current_status) in ("candidate", "in_review"):
                    try:
                        with db.begin_nested():
                            approve_fact(db, admin_user, record.id, record.current_version_id,
                                "Automatic exact-heading verification on an authorized, live university page; source snapshot and identity preserved.", None)
                        stats["auto_verified"] += 1
                    except Exception as exc:
                        stats["errors"].append("not eligible for page approval: " + str(exc)[:160])
            db.commit()  # small durable batches; no bulk update and no invented facts
        except Exception as exc:
            db.rollback()
            stats["errors"].append(f"{page}: {str(exc)[:140]}")
    return stats


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Discover REAL programme pages only on permitted official university domains")
    parser.add_argument("--domains-csv", help="CSV with domain,fetch_permitted (yes only for permission-confirmed domains)")
    parser.add_argument("--limit-universities", type=int, default=10)
    parser.add_argument("--offset", type=int, default=0)
    parser.add_argument("--all", action="store_true", help="Process all permitted university domains instead of a batch")
    parser.add_argument("--repeat-hours", type=int, default=0, help="Run continuously every N hours; safe for a dedicated Docker worker")
    parser.add_argument("--max-pages-per-university", type=int, default=12)
    parser.add_argument("--commit", action="store_true", help="Persist only actually fetched/matched evidence")
    parser.add_argument("--auto-verify-page", action="store_true", help="Approve only exact-heading page facts for already-approved institutions, with audit")
    parser.add_argument("--admin-email", help="Existing authorized admin email used for audit attribution")
    parser.add_argument("--export-domains", help="Export real candidate official domains from DB, without claiming permission")
    parser.add_argument("--authority-csv", help="Optional live government/accreditor page URLs, matched against DB programme and university; see README")
    args = parser.parse_args(argv)
    if (not 1 <= args.limit_universities <= 500 or not 1 <= args.max_pages_per_university <= 40
            or args.offset < 0 or args.repeat_hours < 0 or (args.auto_verify_page and (not args.commit or not args.admin_email))):
        parser.error("invalid budget or --auto-verify-page requires --commit and --admin-email")
    allowed = accepted_domains(Path(args.domains_csv)) if args.domains_csv else set()
    if not allowed and not args.export_domains and not args.authority_csv:
        parser.error("no approved website domains in CSV; refusing to scrape arbitrary sites")
    db = SessionLocal()
    try:
        rows = db.execute(select(University, Program).join(Program, Program.university_id == University.id)
            .where(Program.publication_status == "candidate", Program.is_active.is_(True))
            .order_by(University.id, Program.id)).all()
        grouped = defaultdict(lambda: {"university": None, "programs": []})
        for uni, p in rows:
            if (uni.external_identifiers or {}).get("demo_fixture"): continue
            raw_host = urlsplit(uni.official_website_url or "").hostname
            if not raw_host: continue
            host = raw_host.lower()
            if not safe_https(f"https://{host}/"): continue
            group = grouped[str(uni.id)]
            group["university"] = uni
            group["host"] = host
            group["programs"].append(p)
        if args.export_domains:
            path = Path(args.export_domains)
            with path.open("w", newline="", encoding="utf-8") as f:
                writer = csv.writer(f)
                writer.writerow(("domain", "fetch_permitted", "university", "programme_count"))
                for group in grouped.values():
                    writer.writerow((group["host"], "no", group["university"].canonical_name, len(group["programs"])))
            print(json.dumps({"exported":len(grouped), "path":str(path),
                              "note":"Permission defaults to NO. Confirm publisher policy before changing it."}))
            return 0
        admin_user = None
        if args.auto_verify_page:
            from app.models import User, UserRole, Role
            from app.models.enums import RoleKey
            admin_user = db.scalar(select(User).where(User.email == args.admin_email))
            if not admin_user or not db.scalar(select(UserRole.user_id).join(Role, Role.id == UserRole.role_id).where(
                    UserRole.user_id == admin_user.id, Role.key == RoleKey.admin)):
                parser.error("admin email is not an authorized GradOrbit administrator")
        groups = [v for v in grouped.values() if v["host"] in allowed]
        registry = authority_rows(Path(args.authority_csv) if args.authority_csv else None)
        program_index = {str(p.id): (p, u) for u,p in rows}
        result = {"universities_available":len(grouped), "universities_permitted":len(groups),
                  "mode":"commit" if args.commit else "preview", "results":[]}
        fetcher = SiteFetcher()
        try:
            chosen_groups = groups if args.all else groups[args.offset:args.offset + args.limit_universities]
            for group in chosen_groups:
                info = scan_university(db, fetcher, group["university"], group["programs"],
                    group["host"], commit=args.commit, auto_verify=args.auto_verify_page,
                    admin_user=admin_user, page_budget=args.max_pages_per_university)
                result["results"].append(info)
                print(json.dumps(info, ensure_ascii=False), flush=True)
            if registry:
                result['authority_evidence'] = scan_authority_rows(
                    db, fetcher, program_index, registry, commit=args.commit)
                for item in result['authority_evidence']:
                    print(json.dumps({'authority_evidence':item}, ensure_ascii=False), flush=True)
        finally:
            fetcher.close()
        print(json.dumps({k:v for k,v in result.items() if k not in ('results', 'authority_evidence')}, ensure_ascii=False))
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    command_args = sys.argv[1:]
    if "--repeat-hours" in command_args:
        ix = command_args.index("--repeat-hours")
        try:
            delay_hours = int(command_args[ix + 1])
        except (ValueError, IndexError):
            sys.exit("--repeat-hours expects a positive whole number")
        if delay_hours < 1:
            sys.exit("--repeat-hours expects a positive whole number")
        while True:
            try:
                main(command_args)
            except Exception as exc:
                print(json.dumps({"worker_cycle_error": str(exc)[:500]}), flush=True)
            time.sleep(delay_hours * 3600)
    else:
        sys.exit(main())
