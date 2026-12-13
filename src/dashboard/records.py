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
) -> list[AuditRecord]:
    """Return verified records for a dashboard filter, newest first."""
    if status_filter == "needs_review":
        rows = store.list_runs("escalate", limit=MAX_ROWS) + store.list_runs(
            "incomplete", limit=MAX_ROWS
        )
        # Stable secondary sort: newest first, then run_id ascending.
        rows.sort(key=lambda record: record.run_id)
        rows.sort(key=lambda record: record.created_at, reverse=True)
        return rows[offset : offset + limit]
    store_filter = None if status_filter == "all" else status_filter
    return store.list_runs(store_filter, limit=limit, offset=offset)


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
