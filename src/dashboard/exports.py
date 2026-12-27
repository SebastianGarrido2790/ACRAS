"""Read-only record exports (Phase 8 A2).

Derived solely from the stored `AuditRecord` — no recomputation of scores,
verdicts, or reports. JSON is the record's canonical serialization; CSV is
a flattened summary for spreadsheets. Because reads go through
`AuditStore.get` (digest-verified) and reconstruction re-verifies hashes,
tampered records fail closed with the same errors as the detail views.
"""

from __future__ import annotations

import csv
import io
import json

from src.assessment.models import AuditRecord

__all__ = ["record_to_csv", "record_to_json"]


def record_to_json(record: AuditRecord) -> bytes:
    """Serialize the stored record canonically (sorted keys, compact)."""
    return json.dumps(
        record.model_dump(mode="json"), sort_keys=True, separators=(",", ":")
    ).encode("utf-8")


def record_to_csv(record: AuditRecord) -> bytes:
    """Flatten the record's summary fields into a single-row CSV document."""
    bundle = record.bundle
    trace = record.trace
    row: dict[str, object] = {
        "run_id": record.run_id,
        "created_at": str(record.created_at),
        "company_id": bundle.company_id,
        "credit_rating": bundle.credit_rating or "",
        "pd": bundle.pd if bundle.pd is not None else "",
        "pd_band_p10": bundle.pd_band.p10 if bundle.pd_band else "",
        "pd_band_p50": bundle.pd_band.p50 if bundle.pd_band else "",
        "pd_band_p90": bundle.pd_band.p90 if bundle.pd_band else "",
        "status": str(trace.status),
        "human_review_required": str(trace.human_review_required).lower(),
        "execution_mode": record.execution_mode.value,
        "divergence": trace.divergence if trace.divergence is not None else "",
        "divergence_threshold": trace.divergence_threshold,
        "reasons": ";".join(reason.value for reason in trace.reasons),
        "report_sha256": record.report_sha256 or "",
        "mode_badge": _mode_badge(record),
    }
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=list(row.keys()))
    writer.writeheader()
    writer.writerow(row)
    return buffer.getvalue().encode("utf-8")


def _mode_badge(record: AuditRecord) -> str:
    from src.dashboard.governance import mode_badge

    return mode_badge(record.execution_mode)
