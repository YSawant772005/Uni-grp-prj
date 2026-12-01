"""Official Australian CRICOS register: source-identified postgraduate offerings.

The register covers courses available to student-visa holders, not every course
in Australia. Multiple locations are not additional programmes. Fees and entry
requirements are deliberately not mapped from this register snapshot.
"""
import json
import re
from urllib.parse import urlencode

from app.ingestion.adapters.base import RunContext, SourceAdapter
from app.ingestion.types import AdapterBatch, CandidateFact, CandidateInstitution, CandidateProgram, SourceDoc

API = "https://data.gov.au/data/api/3/action/datastore_search"
RESOURCE_ID = "48cacf69-2082-415e-9595-f17d0c3a4af0"
METADATA_URL = "https://data.gov.au/data/api/3/action/package_show?id=e5ae7059-bfa8-4fa4-a5c0-c13cf3520193"
LEVELS = {"Masters Degree (Coursework)", "Masters Degree (Research)", "Masters Degree (Extended)"}
DOCTORAL_LEVEL = "Doctoral Degree"
PHD_TITLE = re.compile(r"\b(?:doctor of philosophy|ph\.?\s*d\.?)\b", re.I)
FIELDS = ("_id", "CRICOS Provider Code", "Institution Name", "CRICOS Course Code",
          "Course Name", "Course Level", "Expired", "Dual Qualification")


def identity(row):
    return "au-cricos:course:" + str(row.get("CRICOS Course Code") or "").strip()


class CricosAdapter(SourceAdapter):
    source_key = "au_cricos_masters"

    def iter_batches(self, ctx: RunContext):
        if not ctx.max_records or not 0 < ctx.max_records <= 50_000:
            raise ValueError("CRICOS requires a positive limit no greater than 50000")
        if not ctx.checkpoint.get("bounded_bulk_snapshot"):
            raise ValueError("CRICOS requires the frozen programme import workflow")
        emitted, offset = 0, 0
        seen = set()
        for _ in range(ctx.max_pages):
            url = API + "?" + urlencode({"resource_id": RESOURCE_ID,
                "filters": json.dumps({"Course Level": sorted(LEVELS | {DOCTORAL_LEVEL}), "Expired": "No"}),
                "fields": ",".join(FIELDS), "sort": "_id asc", "limit": 1000, "offset": offset})
            result = ctx.fetcher.get(url)
            payload = json.loads(result.text())
            if payload.get("success") is not True or not isinstance(payload.get("result", {}).get("records"), list):
                raise ValueError("Invalid CRICOS datastore response")
            rows = payload["result"]["records"]
            grouped, warnings = {}, []
            for row in rows:
                if not set(FIELDS).issubset(row):
                    raise ValueError("CRICOS schema changed: required fields missing")
                if row["Course Level"] not in LEVELS | {DOCTORAL_LEVEL} or row["Expired"] != "No":
                    warnings.append("non-postgraduate or expired row held")
                    continue
                if row["Dual Qualification"] != "No":
                    warnings.append("dual or unknown qualification held for review")
                    continue
                provider, course, name, title = (str(row.get(k) or "").strip() for k in
                    ("CRICOS Provider Code", "CRICOS Course Code", "Institution Name", "Course Name"))
                if not re.fullmatch(r"[0-9]{5}[A-Z]", provider) or not re.fullmatch(r"(?:[0-9]{6}[A-Z]|[0-9]{7})", course) or not name or not title:
                    warnings.append("missing or invalid CRICOS identity held")
                    continue
                level = "masters"
                if row["Course Level"] == DOCTORAL_LEVEL:
                    if not PHD_TITLE.search(title):
                        warnings.append("doctoral award without explicit PhD title held")
                        continue
                    level = "phd"
                key = identity(row)
                if key in seen:
                    continue
                seen.add(key)
                locator = f"records[CRICOS Course Code={course}]"
                institution = grouped.setdefault(provider, CandidateInstitution(
                    external_key=f"au-cricos:provider:{provider}", name=name,
                    country_code="AU", country_name="Australia",
                    identifiers={"cricos_provider_code": provider},
                    identifier_scopes={"cricos_provider_code": "reporting_unit"}))
                if institution.name != name:
                    raise ValueError("Conflicting CRICOS provider names")
                institution.programs.append(CandidateProgram(external_key=key, title=title,
                    degree_level=level, facts=[
                        CandidateFact("program_title_as_reported", {"title": title}, excerpt=title, locator=locator),
                        CandidateFact("degree_level_as_reported", {"level": row["Course Level"]},
                                      excerpt=row["Course Level"], locator=locator)]))
                emitted += 1
                if emitted >= ctx.max_records:
                    break
            yield AdapterBatch(document=SourceDoc(url=url, content=result.content,
                document_type="json", title="CRICOS postgraduate course register snapshot",
                http_status=result.status, retrieval_attempt_count=result.attempts),
                institutions=list(grouped.values()), warnings=warnings, skipped_records=len(warnings))
            offset += len(rows)
            if emitted >= ctx.max_records or offset >= payload["result"]["total"]:
                return
            if not rows:
                raise ValueError("CRICOS returned an empty page before its reported total")
        raise ValueError("CRICOS page budget exhausted before source enumeration completed")
