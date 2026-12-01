# Main + data pipeline integration (2026-10-24)

This integration retains Main's student UI, named Master's degree matching and
`/universities` autocomplete API, while bringing over the identity/verification,
source-backed catalogue, source-directory, and admin review functionality from
`feature-db-data-pipeline`.

## Changes

- Add source-attributed institution and programme identities, evidence/history,
  directory releases, publication review, archived reviews, and ingestion connectors.
- Add administrator pages for institution identity, institution evidence review,
  and individual programme publication. Existing Main student pages remain.
- Retain `StudentProfile.desired_degree_title` and exact-degree matching.
  Recommendation discovery now additionally requires an approved institution
  (demo fixtures explicitly marked `demo_fixture` remain visible).
- New Alembic merge revision `c8e30fdb7412` joins the Main profile migration
  and the pipeline migration branch. The expected result is exactly one head.
- Remove automatic Alembic upgrade and demo-seed calls from API container startup;
  all schema/seed changes must be run explicitly.

## Important operational steps

1. Make a Git branch and take a **verified PostgreSQL backup** before any migration.
   Do not assume the patch's source-code backups protect your PostgreSQL data.
2. Review `git diff` and `backend/alembic/versions/` before migrating.
3. Stop application writers. Start PostgreSQL (e.g. `docker compose up -d db`).
4. Preview migration graph:
   `docker compose run --rm api alembic heads`
   `docker compose run --rm api alembic current`
   `docker compose run --rm api alembic history`
5. **Test a restore and migration against a disposable copy first.** Then,
   after confirming your target DB and full backup, run:
   `docker compose run --rm api alembic upgrade head`
6. Seed only if needed for local demonstration:
   `docker compose run --rm api python -m app.db.seed`
7. Start application:
   `docker compose up --build -d`
8. Validate `/api/v1/health`, login, dashboard, degree/profile save, university
   autocomplete, ingestion, the three admin-review screens and recommendations.

## Compatibility constraints

- Requires PostgreSQL 16, the backend requirements and frontend package dependencies.
- Real institutions lacking approved institutional review may disappear from student
  discovery and recommendations until they are approved; this is intentional.
- Directory tables need a separate ROR directory import. Schema changes do not
  automatically populate official institution or programme data.
- Existing local dev config is maintained. **Do not assume this is a production
  security hardening**: enabling least-privilege DB roles and the strict isolated
  test/recovery stacks requires separate deployment work.
- No live Postgres migrations or integration tests were executed as part of
  generating the patch; verify in your environment before deployment.
- Do not commit `.env`, database passwords, `node_modules`, or locally generated
  database backups. Rotate any credential already committed to Git.

## Rollback

Use the package's `RESTORE-PATCH.py` with the precise backup directory printed
by the installer. This restores source files only. Database changes require
restoring the validated PostgreSQL backup: Alembic graph downgrade alone is
not a substitute for a data-safe restore.
