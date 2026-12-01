# Global Master's ingestion

Checked on 25 October 2026. The 50,000 target is a ceiling, **not a supported availability claim**. No synthetic programme, university, tuition or admission data is used.

## Measured source coverage

Complete bounded enumerations were downloaded and replayed through the actual adapters. Counts below exclude invalid identities, duplicate identifiers and unsupported joint/dual offerings. They count source-identified offerings/tracks, not independently verified qualification families or open admissions.

| Source | Retrieved rows | Unique valid offerings | New candidates in database plan |
| --- | ---: | ---: | ---: |
| Netherlands DUO/RIO | 2,752 | 2,194 | 1,501 |
| France Mon Master, campaign 2025 | 8,167 | 8,155 | 2,691 |
| Australia CRICOS | 4,083 | 3,829 | 3,065 |
| Total | 15,002 | **14,178** | **7,257** |

The source-observed shortfall is **35,822**. Database planning further excludes 4,059 existing French programmes and programmes belonging to ambiguous/unreconciled institutions, including different provider codes sharing the same normalized institution name. The database also already contains 10 Spanish UAL candidates; those are not counted as newly acquired source supply. France is historical; CRICOS covers student-visa courses rather than all Australian programmes; RIO includes registry offerings rather than confirmed open applications.

Audit evidence is retained locally in `.ingestion_cache/global-masters-20261025/`: official metadata, raw response bodies, URL/checksum/retrieval receipts, immutable snapshot manifests, `coverage.json`, the database backup, and `plan.json`. Raw data and backups are ignored by Git. The coverage report identifies both the snapshot hash and the parser hash. An offline audit can re-evaluate immutable responses after a parser correction without pretending they were fetched again.

## Committed database result

The protected import committed **7,257 new candidates**, bringing the database from **4,069 to 11,326 programmes**: 3,065 Australia, 6,750 France, 1,501 Netherlands and 10 existing Spain records. All 11,326 remain candidates; no publication approvals were made. There are zero duplicate accepted programme identifiers. The original-row fingerprint check passed, including all 7 users, 5 student profiles, existing programmes, evidence and review records. Source registry metadata is the existing import workflow's explicit exception to the original-row fingerprint set.

The first attempted transaction correctly rolled back when it encountered a within-snapshot provider-name collision. Planning was corrected to hold those providers; its regression test and the revised transaction then passed. The database schema revision remains `c8e30fdb7412`.

`GLOBAL_MASTERS_VERIFICATION.json` records the independently queried committed state. `GLOBAL_MASTERS_SOURCE_COVERAGE.json` records source supply before institution-review holds; its `database_imported: 0` describes the read-only audit command, not the separate apply operation. The sources' release versions were checked again after capture and were unchanged. No claim is made that all source offerings correspond to distinct qualification families, current applications or reviewer-verified programme pages.

## Official source decisions

| Country | Source and evidence | Decision |
| --- | --- | --- |
| Netherlands | [DUO HO Opleidingsoverzicht](https://onderwijsdata.duo.nl/datasets/ho_opleidingsoverzicht), CKAN resource `ffffa7ad-e6a2-4ba7-9fc2-a09df4128555`; metadata declares CC BY | Supported through existing frozen capture/plan/apply workflow. Explicit MASTER, provider ID and offering UUID required. Release inspected: 2026-10-23. |
| Australia | [Department of Education CRICOS](https://data.gov.au/data/dataset/cricos), resource `48cacf69-2082-415e-9595-f17d0c3a4af0`; metadata declares CC BY 2.5 Australia | New paginated official connector. Actual coursework/research/extended Master classifications, non-expired, non-dual only. Course codes may be six digits plus a letter or seven numeric digits, as observed in the official data. Release inspected: 2026-09-30. |
| France | [MESRE Mon Master](https://data.enseignementsup-recherche.gouv.fr/explore/dataset/fr-esr-mon_master/), Licence Ouverte | Existing connector orchestrated globally. Campaign 2025 only. Release metadata: 2025-12-04. Titles and tracks are source-reported. |
| USA | [NCES IPEDS Completions](https://nces.ed.gov/ipeds/survey-components/7), [official survey instructions](https://nces.ed.gov/IPEDS/use-the-data/download-survey-material/2014/completions/package_10_80.pdf) | Not a catalogue-title connector. CIP plus award-level data aggregates completions; multiple actual programmes can share a CIP. Even with the Master's award code known, a CIP label must not be promoted to an actual programme title. Existing completions adapter remains disabled. Official university catalogues or an authorized programme-level feed are still needed. |
| UK | [HESA Discover Uni dataset](https://www.hesa.ac.uk/data-and-analysis/discover-uni-dataset) | Open CC BY data, but undergraduate scope. It is not used to manufacture postgraduate Master's records, including by assuming integrated undergraduate Master's awards are postgraduate offerings. University-level catalogue sources still require individual evaluation. |
| Canada | [EduCanada programme search](https://w05.educanada.ca/), [reuse terms](https://www.educanada.ca/notices-avis.aspx?lang=eng) | Official search exposes Master's options, but no supported bulk feed was established. The page warns that updates are paused and results reflect July 2026. Commercial redistribution requires permission under the stated terms. Not enabled; no count claimed. |
| Germany | [HRK Higher Education Compass collaboration terms](https://www.hochschulkompass.de/en/about-us/collaborative-partners.html) | Programme-level data exists, but use is governed by a collaboration agreement and restrictions on modifications. No agreement is available in this project. Not enabled; no count claimed. |
| India | [AISHE directory](https://dashboard.aishe.gov.in/), [Maharashtra DTE approved programmes](https://ugpg26.dtemaharashtra.gov.in/), [ME/MTech listings](https://ugpg26.dtemaharashtra.gov.in/Admin/frmFilterChoiceCode?ProgramID=11) | Official programme listings exist. No documented, reusable national Master's bulk/API source was established. DTE is state-specific and its site states all rights reserved; the landing-page course total includes UG and other levels. No automated bulk connector or count is claimed without a supported export and clarified reuse permission. |
| Spain | Existing official UAL connector | Preserved unchanged. Its 10 existing database candidates are reported separately, not added to this acquisition's counts. |

These decisions describe the sources examined, not a claim that no other legally usable source exists in these countries. Gaps cannot be filled with institution directories, taxonomy labels, student counts, or generated titles.

## Commands

Run from `backend` with the backend dependencies installed and the intended database URL configured. On the Windows host the existing database is on `localhost:5433`; in Compose it is `db:5432`. The development target guard rejects other addresses. Do not change the database name or role to bypass its checks.

```powershell
python -m app.ingestion.cli global-import --target 50000
python -m app.ingestion.cli global-import --target 50000 --resume
python -m app.ingestion.cli global-import --target 50000 --phase audit
```

`capture` is the default and writes source snapshots only. `--workspace` selects their directory. `--source` may be repeated for a subset of supported sources. An unreachable source produces a nonzero exit status and a recorded failure while independent sources continue. A legitimate shortfall is reported without manufacturing more records. `--resume` requires identical limits, parser and source release; completed HTTP responses are checksum-verified and reused. If the release changes, use a new workspace. `audit` is network-free and explicitly re-evaluates a frozen capture with the current parser.

Create a real `pg_dump -Fc` backup before planning. Then use the **same command** with explicit phases:

```powershell
python -m app.ingestion.cli global-import --target 50000 --phase plan --backup PATH_TO_BACKUP
python -m app.ingestion.cli global-import --target 50000 --phase apply --confirm HASH_FROM_PLAN
python -m app.ingestion.program_coverage --target development
```

The target caps **new** candidates in this operation. It is not a promise of reaching 50,000 total rows. Planning is read-only. Apply checks the exact plan digest, backup checksum, code checksum, database role/name/revision and original row fingerprints. Existing source identities are skipped. Ambiguous institutions and conflicting source identities are held. Apply uses the existing pipeline inside one outer PostgreSQL transaction and an advisory lock. A failed or interrupted apply rolls back; rerunning the exact plan is idempotent. Human fact verification and publication approval remain separate.

`backend/db/verify_global_programmes.sql` supplies an additional read-only SQL check for provenance, duplicates, candidate status and account/profile counts. A row count alone is not proof of account preservation; the protected import compares original row fingerprints.

## Tests and limits

```powershell
python -m pytest tests/test_global_import.py
```

The new offline tests cover exact Master's filtering, numeric official codes, schema drift, duplicate locations, paging, bounds, HTTP retry behaviour, target caps, checksummed resume and conflicting source identities. `tests/test_global_import_postgres.py` is opt-in and refuses to initialize anything except an empty dedicated test database on `127.0.0.1:55439`, named `uni_shortlist_global_import_test`, with role `uni_shortlist_test`. It exercises candidate persistence, repeat apply, interruption rollback and unchanged user/profile records. It never uses the shared destructive `db` fixture or the development URL.

Validation performed: 16 new offline tests passed; the dedicated PostgreSQL end-to-end test passed, including the within-snapshot provider-name collision regression. Of 35 selected existing offline ingestion regression tests, 34 passed and one existing webpage-adapter expectation failed (`TestWebPageAdapter.test_html_extraction_ties_each_value_to_its_passage`: no programme emitted). That adapter was already modified before this work and was not edited here. Frontend files were not changed by this work; no claim is made that the entire pre-existing working tree passes its full test suite.

No schema migration, reset, seed, archive, deletion or frontend change is required for this extension. Captured source facts remain candidates; unavailable tuition, requirements, application dates and programme URLs remain unknown.
