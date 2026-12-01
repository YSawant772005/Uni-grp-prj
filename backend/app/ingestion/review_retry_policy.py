"""Pure scheduling decisions for the GradOrbit unattended review worker.

The scheduler does not determine eligibility. All verification requirements are
provided by the audited review-automation service.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone


def _utc(value: str) -> datetime:
    parsed = datetime.fromisoformat(value)
    if parsed.tzinfo is None:
        raise ValueError("Unattended worker checkpoint time must include a timezone")
    return parsed.astimezone(timezone.utc)


def should_refresh(state: dict, now: datetime, *, hours: int) -> bool:
    """Allow a new approved-source refresh after a bounded interval."""
    if not state.get("last_refresh_at"):
        return True
    return now >= _utc(state["last_refresh_at"]) + timedelta(hours=hours)


def recheck_reason(state: dict, marker: tuple[str, str] | None,
                   now: datetime, *, hours: int) -> str | None:
    """Initial scan, new ingestion, or periodic retry — whichever occurs first."""
    if not state.get("has_completed_initial_scan"):
        return "initial_scan"
    previous = tuple(state["last_ingestion_marker"]) if state.get("last_ingestion_marker") else None
    if marker is not None and (previous is None or marker > previous):
        return "new_source_evidence"
    if not state.get("last_completed_at"):
        return "missing_checkpoint_time"
    if now >= _utc(state["last_completed_at"]) + timedelta(hours=hours):
        return "scheduled_recheck"
    return None
