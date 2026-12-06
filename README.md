# University Shortlisting Tool

**Evidence-first international Master's shortlisting platform for Indian applicants.**

Built around strict product specifications (`docs/API_Contract.md`, `docs/Database_Schema.md`, `docs/UI_Flow_and_Routes.md`, `docs/rules.md`), this application replaces opaque university directories with transparent eligibility evaluation, explainable shortlists (**Ambitious / Target / Safer-fit**), financial/ROI modelling, and verifiable fact provenance.

---

## Problem Statement

Indian students applying for Master's programs abroad rely on fragmented portals that frequently conflate **eligibility**, **admission likelihood**, and **program fit**, display `$0` when tuition is missing, and hide data sources. Applicants need a decision-support workspace that is fast to onboard, mathematically consistent, and honest about what is verified versus unknown.

## Target Users & Actors

| Actor | Role in Product |
|---|---|
| **Student Applicant** | Completes 8-question onboarding, discovers programs, runs deterministic eligibility & fit scoring, compares options side-by-side, and models total cost/loans/ROI |
| **Researcher / Reviewer** | Audits candidate facts, conflicting sources, and review queues |
| **Administrator** | Manages official source registries, ingestion jobs, and audit logs |

## Key Product Principles & Features

- **8-Question Quick Onboarding (`/onboarding`):** Captures essential academic, budget, country, and priority constraints up front; optional details stay progressive.
- **Deterministic Eligibility & Shortlist Tiers (`/shortlist`):** Separates hard eligibility checks (`eligible` / `ineligible` / `unknown` for mandatory requirements) from normalized fit scoring (`Ambitious`, `Target`, `Safer-fit`) with per-requirement explanations.
- **Money & Data Honesty:** Missing tuition or outcome data is stored and rendered explicitly as `unavailable` (`amount: null`), never `$0`. Seed fixtures are strictly flagged `DEMO FIXTURE` and never marked `verified`.
- **Evidence & Provenance Tracking:** 42-table PostgreSQL schema tracks `sources`, `source_documents`, `fact_records`, `fact_versions`, `fact_evidence`, and `fact_review_events`.
- **Finance, Scholarships, Loans & ROI (`/finance`, `/scholarships`, `/loans`, `/roi`):** Multi-currency aware cost scenario and outcome views computed authoritatively on the backend.

## Architecture & Tech Stack

```text
Browser (Vue 3 + TypeScript + Pinia + Vue Router)
        â”‚
        â–¼  REST (/api/v1, HttpOnly Cookie JWT)
NGINX Reverse Proxy
        â”‚
        â–¼
FastAPI Backend (SQLAlchemy 2 + Alembic + APScheduler)
        â”‚
        â–¼
PostgreSQL 16 (42 relational tables Â· 78 FKs Â· 29 CHECK constraints)
```

- **Frontend:** Vue 3, TypeScript, Vite, Pinia, Vue Router
- **Backend:** Python 3.11, FastAPI, SQLAlchemy 2, Alembic, argon2, slowapi
- **Database:** PostgreSQL 16+
- **Infrastructure:** Docker Compose + NGINX

## Product Specifications (`docs/`)

- [`docs/UI_Flow_and_Routes.md`](docs/UI_Flow_and_Routes.md) â€” User journeys, route inventory, states, and product principles
- [`docs/API_Contract.md`](docs/API_Contract.md) â€” `/api/v1` endpoint contracts, error envelopes, pagination, and auth rules
- [`docs/Database_Schema.md`](docs/Database_Schema.md) â€” Full relational & provenance schema
- [`docs/rules.md`](docs/rules.md) â€” Engineering and data-honesty guardrails
- [`docs/UNIVERSITY_SHORTLISTING_PROJECT_STATUS.md`](docs/UNIVERSITY_SHORTLISTING_PROJECT_STATUS.md) â€” Recorded architectural decisions and milestone verification log

## Quick Start

### With Docker Compose
```bash
cp .env.example .env
docker compose up --build
```
- Web app via NGINX: `http://localhost:8080` (or `WEB_PORT` in `.env`)
- Vite dev server: `http://localhost:5173`

### Local Development
```bash
# Backend
cd backend
python -m venv .venv && .venv\Scripts\activate
pip install -r requirements.txt
set DATABASE_URL=postgresql+psycopg://user:pass@localhost:5432/uni_shortlist
alembic upgrade head
uvicorn app.main:app --reload --port 8000

# Frontend
cd frontend
npm install
npm run dev
```

## Known Limitations & Deferred MVP Scope

- **Deferred from MVP** (documented in `docs/UI_Flow_and_Routes.md` & `PROJECT_STATUS.md`): password-reset email delivery, transcript/resume upload parsing, student reviews, notifications, account export/deletion, and temporary public compare links.
- **Search & Jobs:** Uses PostgreSQL FTS/`ILIKE` and in-process `APScheduler` by design for MVP simplicity before introducing Elasticsearch or Redis/Celery.
- **Demo Fixtures vs. Live Data:** Local development seeds explicitly labelled synthetic `DEMO FIXTURE` rows alongside permissive public source ingestion connectors (`app/ingestion/`).

## Roadmap

1. Expand verified public ingestion connectors with live university source citations.
2. Add user funnel telemetry across onboarding completion and shortlist comparison.
3. Enable async document/transcript extraction and public read-only compare links.


## My Role & Product Management Contributions (@YSawant772005)

- **Role:** Product Builder & Spec Author (User Journeys -> Data Honesty Rules -> MVP Prioritization -> Full-Stack Execution)
- **MVP Scope & Prioritization:** Designed an 8-question fast onboarding loop and deliberately deferred 6 non-core features (email reset, transcript parsing, student reviews, public compare, notifications, export) in [UNIVERSITY_SHORTLISTING_PROJECT_STATUS.md](docs/UNIVERSITY_SHORTLISTING_PROJECT_STATUS.md) to ship the core shortlisting & ROI engine cleanly.
- **Data-Honesty Product Rules:** Enforced separation of hard Eligibility vs. Fit Tiers (Ambitious / Target / Safer-fit) and prohibited fake $0 tuition placeholders—requiring explicit unavailable states and flagged DEMO FIXTURE records ([docs/rules.md](docs/rules.md)).
- **Spec-First Alignment:** Authored [UI_Flow_and_Routes.md](docs/UI_Flow_and_Routes.md), [API_Contract.md](docs/API_Contract.md), and [Database_Schema.md](docs/Database_Schema.md) (42 provenance-tracked tables) prior to UI/API build.
