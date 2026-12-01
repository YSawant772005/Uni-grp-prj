"""Unattended source-backed approvals and automatic evidence retries for GradOrbit.

Processes ALL reviewable records in each of four queues in audited batches, not
only visible records. Strict existing evidence policies remain mandatory. No
human click is required for eligible approvals. Skipped records remain pending.

Persistent, single-worker Docker process; never tied to a browser tab.
"""
from __future__ import annotations

import argparse
import fcntl
import json
import logging
import os
import signal
import tempfile
import time
import uuid
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import select

from app.db.session import SessionLocal
from app.models import IngestionJob, User
from app.models.enums import RoleKey, UserStatus
from app.ingestion.review_retry_policy import recheck_reason, should_refresh
from app.services.review_automation_all import run_page

logger = logging.getLogger("gradorbit.review_retry")
CATEGORIES = ("fact", "identity", "institution", "programme")
APPROVAL_POLICY = "unattended-official-evidence-review-v2"
_STOP = False


def _signal_stop(_signum: int, _frame: object) -> None:
    global _STOP
    _STOP = True


def _cursor(job: IngestionJob) -> tuple[str, str]:
    assert job.finished_at is not None
    dt = job.finished_at
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).isoformat(timespec="microseconds"), str(job.id)


def _read_state(path: Path) -> dict:
    if not path.exists():
        return {}
    state = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(state, dict) or state.get("schema_version") != 1:
        raise ValueError("Retry checkpoint is unreadable. Refusing to silently reset it.")
    return state


def _write_state(path: Path, state: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(dir=path.parent, prefix=".retry-", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as file:
            json.dump(state, file, indent=2, sort_keys=True)
            file.write("\n")
            file.flush()
            os.fsync(file.fileno())
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def _admin_user(email: str | None) -> uuid.UUID:
    """No hardcoded demo ID or arbitrary first-admin impersonation."""
    with SessionLocal() as db:
        users = db.scalars(select(User).where(
            User.status == UserStatus.active,
            User.deleted_at.is_(None),
            *([User.email == email] if email else []),
        )).all()
        admins = [u for u in users if any(str(role.key) == RoleKey.admin.value for role in u.roles)]
        if len(admins) != 1:
            raise ValueError("Exactly one active administrator must match; supply --admin-email to select a specific account.")
        return admins[0].id


def _active_admin(db, user_id: uuid.UUID) -> User:
    user = db.get(User, user_id)
    if (user is None or str(user.status) != "active" or user.deleted_at is not None
            or not any(str(role.key) == RoleKey.admin.value for role in user.roles)):
        raise PermissionError("Review retry operator is no longer an active admin; automation stopped.")
    return user


def _ingestion_marker(db) -> tuple[str, str] | None:
    """Latest finished permitted ingestion (success OR partial).

    Treat a completed source refresh as a signal to recheck. A no-change
    refresh can trigger an extra read-only eligibility scan, but cannot grant
    approvals without passing the strict evidence checks.
    """
    job = db.scalar(select(IngestionJob).where(
        IngestionJob.finished_at.is_not(None),
        IngestionJob.status.in_(("succeeded", "partial")),
        IngestionJob.source_id.is_not(None),
    ).order_by(IngestionJob.finished_at.desc(), IngestionJob.id.desc()).limit(1))
    return _cursor(job) if job else None


def _run_all_queues(actor_id: uuid.UUID, *, dry_run: bool = False) -> dict:
    summary: dict = {"policy": APPROVAL_POLICY, "dry_run": dry_run, "categories": {}}
    for category in CATEGORIES:
        if _STOP:
            raise InterruptedError("Stopped between review batches; checkpoint not advanced.")
        current_cursor = None
        counts = Counter()
        skip_reasons = Counter()
        while True:
            if _STOP:
                raise InterruptedError("Stopped between review batches; checkpoint not advanced.")
            with SessionLocal() as db:
                actor = _active_admin(db, actor_id)
                result = run_page(db, actor, category=category, cursor=current_cursor,
                                  limit=25,
                                  dry_run=dry_run, request_id=None)
                if not dry_run:
                    db.commit()  # Per-batch durable audited decisions.
            for key in ("checked", "eligible", "approved", "skipped"):
                counts[key] += int(result.get(key) or 0)
            skip_reasons.update(result.get("reasons") or {})
            next_cursor = result.get("next_cursor") if result.get("has_more") else None
            current_cursor = uuid.UUID(str(next_cursor)) if next_cursor else None
            if counts["checked"] and counts["checked"] % 1000 == 0:
                logger.info("%s progress: checked=%s, approved=%s, skipped=%s",
                            category, counts["checked"], counts["approved"], counts["skipped"])
            if not current_cursor or result.get("checked") == 0:
                break
        summary["categories"][category] = {**counts, "reasons": dict(skip_reasons)}
        logger.info("%s: %s", category, json.dumps(summary["categories"][category], sort_keys=True))
    summary["finished_at"] = datetime.now(timezone.utc).isoformat()
    return summary


def _refresh_permitted_due_sources(max_jobs: int) -> int:
    """Optional fetch: only enabled registry sources with an approved refresh schedule.

    Never bypass source limits, access policy or the existing job queue worker.
    """
    from app.core.scheduler import drain_queued_jobs
    from app.ingestion.pipeline import enqueue_due_refreshes
    with SessionLocal() as db:
        queued = len(enqueue_due_refreshes(db))
        db.commit()
    if queued:
        logger.info("Queued %s approved, due source refreshes", queued)
    processed = 0
    while not _STOP and processed < max_jobs:
        n = drain_queued_jobs(limit=min(2, max_jobs - processed))
        processed += n
        if not n:
            break
    return processed


def _cycle(state_file: Path, actor_id: uuid.UUID, *,
           refresh_due: bool, preview: bool,
           recheck_hours: int, refresh_hours: int,
           max_refresh_jobs: int) -> bool:
    """Autonomously refresh permitted sources, then approve eligible records.

    A checkpoint advances only after *all* queues finish. Partial batches are
    committed through the audited review service; replays are idempotent as
    already-approved records no longer satisfy the candidate-status checks.
    """
    state = _read_state(state_file)
    now = datetime.now(timezone.utc)
    if refresh_due and not preview and should_refresh(state, now, hours=refresh_hours):
        try:
            count = _refresh_permitted_due_sources(max_refresh_jobs)
        except Exception:
            # A temporary source fetch failure must not suppress the separate
            # approval pass against *already recorded* valid evidence.
            # Keep refresh timestamp unchanged so it can be retried.
            logger.exception("Permitted source refresh failed; checking stored evidence instead")
        else:
            logger.info("Permitted source refresh processed %s job(s)", count)
            state["schema_version"] = 1
            state["last_refresh_at"] = datetime.now(timezone.utc).isoformat()
            _write_state(state_file, state)

    with SessionLocal() as db:
        marker = _ingestion_marker(db)
    reason = recheck_reason(state, marker, datetime.now(timezone.utc), hours=recheck_hours)
    if not reason and not preview:
        return False

    logger.info("Automatic four-queue review: reason=%s marker=%s preview=%s",
                reason or "preview_requested", marker, preview)
    summary = _run_all_queues(actor_id, dry_run=preview)
    if not preview:
        state.update({"schema_version": 1, "has_completed_initial_scan": True,
                      "last_ingestion_marker": list(marker) if marker else None,
                      "last_completed_at": datetime.now(timezone.utc).isoformat(),
                      "last_trigger": reason,
                      "last_report": summary})
        _write_state(state_file, state)
    logger.info("Four-queue review complete: %s", json.dumps(summary, sort_keys=True))
    return True


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="GradOrbit unattended evidence-based verification and approval.")
    parser.add_argument("--admin-email", default=os.getenv("GRADORBIT_RETRY_ADMIN_EMAIL"))
    parser.add_argument("--state-file", default="/state/retry-state.json")
    parser.add_argument("--poll-seconds", type=int, default=180)
    parser.add_argument("--once", action="store_true", help="Run one check, then exit.")
    parser.add_argument("--preview", action="store_true", help="Read-only preview; no approvals or checkpoint update.")
    parser.add_argument("--refresh-due", action="store_true", default=True,
                        help="Compatibility flag: permitted due-source refresh is enabled by default.")
    parser.add_argument("--no-source-refresh", action="store_true",
                        help="Disable due-source ingestion; still recheck stored evidence.")
    parser.add_argument("--recheck-hours", type=int, default=6,
                        help="Maximum hours between full eligible-review scans (default 6).")
    parser.add_argument("--refresh-hours", type=int, default=6,
                        help="Minimum hours between checks for due permitted sources (default 6).")
    parser.add_argument("--max-refresh-jobs", type=int, default=8,
                        help="Maximum jobs drained in one source-refresh cycle (default 8).")
    args = parser.parse_args(argv)
    if not 30 <= args.poll_seconds <= 86400:
        parser.error("--poll-seconds must be between 30 and 86400")
    if not (1 <= args.recheck_hours <= 168 and 1 <= args.refresh_hours <= 168):
        parser.error("--recheck-hours and --refresh-hours must be between 1 and 168")
    if not 1 <= args.max_refresh_jobs <= 100:
        parser.error("--max-refresh-jobs must be between 1 and 100")
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    signal.signal(signal.SIGTERM, _signal_stop)
    signal.signal(signal.SIGINT, _signal_stop)
    path = Path(args.state_file).resolve()
    path.parent.mkdir(parents=True, exist_ok=True)
    with (path.parent / "retry-worker.lock").open("a+") as lock:
        try:
            fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            logger.error("Another retry worker is already active for %s", path.parent)
            return 3
        try:
            actor_id = _admin_user(args.admin_email)
            logger.info("Starting unattended evidence-backed reviewer (operator ID %s; scheduled source refresh=%s)",
                        actor_id, not args.no_source_refresh)
            while not _STOP:
                try:
                    _cycle(path, actor_id, refresh_due=not args.no_source_refresh,
                           preview=args.preview, recheck_hours=args.recheck_hours,
                           refresh_hours=args.refresh_hours,
                           max_refresh_jobs=args.max_refresh_jobs)
                except (PermissionError, ValueError, json.JSONDecodeError):
                    logger.exception("Unsafe configuration or checkpoint: exiting rather than approving")
                    return 2
                except InterruptedError:
                    logger.info("Stopped cleanly. Unfinished recheck will be retried.")
                    break
                except Exception:
                    logger.exception("Cycle failed. Checkpoint unchanged; the next cycle will retry.")
                    if args.once:
                        return 1
                if args.once or args.preview:
                    break
                remaining = args.poll_seconds
                while remaining > 0 and not _STOP:
                    chunk = min(5, remaining)
                    time.sleep(chunk)
                    remaining -= chunk
        finally:
            fcntl.flock(lock.fileno(), fcntl.LOCK_UN)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
