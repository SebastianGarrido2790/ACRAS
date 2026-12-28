"""Read-only record projections shared by the dashboard API and HTML views.

Governed by:
    P6-02-FR-03: status filtering (`all`, `success`, `escalate`, `incomplete`,
        and combined `needs_review`) ordered newest-first by `created_at`.
    P6-02-FR-04: stored-record metadata comes from verified `AuditStore` reads.
    D6-03a (Option 1): read-only; no update, delete, or disposition path exists.

No business logic lives here: status, reasons, and review flags are copied from
the immutable record. The module never reconstructs or alters an outcome.
"""

from __future__ import annotations

from typing import Any, Literal

from src.assessment.audit_store import AuditStore
from src.assessment.models import AuditRecord

RunFilter = Literal["all", "success", "escalate", "incomplete", "needs_review"]

RUN_FILTERS: tuple[RunFilter, ...] = (
    "all",
    "success",
    "escalate",
    "incomplete",
    "needs_review",
)

#: Upper bound shared with `AuditStore.list_runs`.
MAX_ROWS: int = 1000

__all__ = [
    "MAX_ROWS",
    "RUN_FILTERS",
    "RunFilter",
    "list_records",
    "record_summary",
]


def list_records(
    store: AuditStore,
    status_filter: RunFilter,
    *,
    limit: int = 100,
    offset: int = 0,
    search: str = "",
    sort: str = "newest",
) -> list[AuditRecord]:
    """Return verified records for a dashboard filter, newest first by default.

    `search` (Phase 8 A3) is a case-insensitive substring match on company_id
    applied over the verified summaries; `sort` accepts "newest" (default,
    unchanged behavior), "oldest", or "company". Unknown sort values fall
    back to newest-first so older callers are unaffected.
    """
    if status_filter == "needs_review":
        rows = store.list_runs("escalate", limit=MAX_ROWS) + store.list_runs(
            "incomplete", limit=MAX_ROWS
        )
        rows.sort(key=lambda record: record.run_id)
        rows.sort(key=lambda record: record.created_at, reverse=True)
    else:
        store_filter = None if status_filter == "all" else status_filter
        rows = store.list_runs(store_filter, limit=MAX_ROWS)

    query = search.strip().lower()
    if query:
        rows = [r for r in rows if query in r.bundle.company_id.lower()]

    if sort == "oldest":
        rows.sort(key=lambda record: record.run_id)
        rows.sort(key=lambda record: record.created_at)
    elif sort == "company":
        rows.sort(key=lambda record: record.run_id)
        rows.sort(key=lambda record: record.bundle.company_id.lower())
    # "newest" (and unknown values): store order is already newest-first;
    # needs_review was sorted newest-first above.
    return rows[offset : offset + limit]


def record_summary(record: AuditRecord) -> dict[str, Any]:
    """Project the immutable record into the non-secret summary fields."""
    return {
        "run_id": record.run_id,
        "created_at": record.created_at,
        "company_id": record.bundle.company_id,
        "status": record.trace.status,
        "human_review_required": record.trace.human_review_required,
        "execution_mode": record.execution_mode,
        "report_sha256": record.report_sha256,
        "reasons": tuple(reason.value for reason in record.trace.reasons),
    }
