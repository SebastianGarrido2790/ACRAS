"""Append-only SQLite audit store with canonical-JSON integrity verification.

Governed by:
    D6-03 (approved 2026-12-10): audit records persist in WAL-mode SQLite with a
        DB-level append-only policy, canonical JSON, and SHA-256 integrity.
    P6-01-FR-22..25: indexed retrieval, no update/delete API, digest verification
        on every read, and duplicate `run_id` rejection.
    P6-01-FR-30: list records by outcome status ordered by creation time.
    INV-9/INV-10: records are read-only decision support; no approval mutation.

The store deliberately exposes no `update` or `delete` method. `BEFORE UPDATE`
and `BEFORE DELETE` triggers abort mutation attempts at the database layer. Reads
recompute the digest over the stored JSON, validate the envelope, and re-check
the indexed columns before returning a record.
"""

from __future__ import annotations

import hashlib
import json
import os
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from pydantic import ValidationError

from src.assessment.models import AuditRecord

#: Default runtime database path; `artifacts/` is gitignored.
DEFAULT_DB_PATH: str = "artifacts/audit/acras_audit.db"

#: Environment override for the database path.
DB_PATH_ENV: str = "ACRAS_AUDIT_DB"

#: The only outcome statuses an audit record may carry.
VALID_STATUSES: frozenset[str] = frozenset({"success", "escalate", "incomplete"})

_SCHEMA = """
CREATE TABLE IF NOT EXISTS audit_runs (
    run_id TEXT PRIMARY KEY,
    correlation_id TEXT NOT NULL,
    company_id TEXT NOT NULL,
    created_at TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('success', 'escalate', 'incomplete')),
    human_review_required INTEGER NOT NULL CHECK (human_review_required IN (0, 1)),
    execution_mode TEXT NOT NULL,
    audit_record_json TEXT NOT NULL,
    record_sha256 TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_audit_runs_correlation_id
    ON audit_runs (correlation_id);
CREATE INDEX IF NOT EXISTS idx_audit_runs_company_id
    ON audit_runs (company_id);
CREATE INDEX IF NOT EXISTS idx_audit_runs_created_at
    ON audit_runs (created_at);
CREATE INDEX IF NOT EXISTS idx_audit_runs_status_created_at
    ON audit_runs (status, created_at);

CREATE TRIGGER IF NOT EXISTS audit_runs_no_update
BEFORE UPDATE ON audit_runs
BEGIN
    SELECT RAISE(ABORT, 'audit_runs is append-only: UPDATE is forbidden');
END;

CREATE TRIGGER IF NOT EXISTS audit_runs_no_delete
BEFORE DELETE ON audit_runs
BEGIN
    SELECT RAISE(ABORT, 'audit_runs is append-only: DELETE is forbidden');
END;
"""

__all__ = [
    "DB_PATH_ENV",
    "DEFAULT_DB_PATH",
    "VALID_STATUSES",
    "AuditIntegrityError",
    "AuditStore",
    "AuditStoreError",
    "DuplicateRunError",
    "RecordNotFoundError",
    "canonical_record_json",
    "record_sha256",
]


class AuditStoreError(RuntimeError):
    """Base class for audit-store failures."""


class DuplicateRunError(AuditStoreError):
    """Raised when a `run_id` already exists; the existing record is preserved."""


class RecordNotFoundError(AuditStoreError):
    """Raised when no stored record matches the requested `run_id`."""


class AuditIntegrityError(AuditStoreError):
    """Raised when a stored record fails digest, schema, or column verification."""


def canonical_record_json(record: AuditRecord) -> str:
    """Serialize a record as canonical JSON (sorted keys, no whitespace).

    `EvidenceBundle.p90_pd` is a computed field derived from `pd_band`; the
    envelope forbids it as an input, so it is excluded from the canonical form
    and recomputed identically on every read.

    Phase 8 B2: the governed-profile stamps (`threshold_profile`,
    `model_preset`) are excluded when they hold their legacy defaults, so
    pre-Phase-8 records (written without those keys) keep identical
    canonical bytes and digests. Non-default stamps are included, binding
    the digest to the effective profile actually used.

    Phase 9: `simulation.pd_floor` follows the same rule — excluded when
    it holds the default (1e-4 is the engine default, but exclusion here
    keys on the *legacy-absent* form: snapshots written before Phase 9
    have no such key, so the field is excluded whenever it equals the
    current default). Post-Phase-9 records written with the default also
    exclude it, keeping one canonical form per semantic record.
    """
    tier3 = record.versions.tier3
    exclude_tier3: set[str] = set()
    if tier3.threshold_profile == "standard":
        exclude_tier3.add("threshold_profile")
    if tier3.model_preset == "promoted_xgboost_isotonic":
        exclude_tier3.add("model_preset")
    exclude_simulation: set[str] = set()
    if record.versions.simulation.pd_floor == 1e-4:
        exclude_simulation.add("pd_floor")
    payload = record.model_dump(
        mode="json",
        exclude={
            "bundle": {"p90_pd"},
            "versions": {"tier3": exclude_tier3, "simulation": exclude_simulation},
        },
    )
    return json.dumps(
        payload,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    )


def record_sha256(record: AuditRecord) -> str:
    """Return the lowercase SHA-256 digest of a record's canonical JSON."""
    return hashlib.sha256(canonical_record_json(record).encode("utf-8")).hexdigest()


class AuditStore:
    """Append-only SQLite persistence for immutable `AuditRecord`s."""

    def __init__(self, db_path: str | Path | None = None) -> None:
        """Resolve the database path from the argument, environment, or default."""
        if db_path is None:
            db_path = os.environ.get(DB_PATH_ENV, DEFAULT_DB_PATH)
        self.db_path = Path(db_path)

    @contextmanager
    def _connection(self) -> Iterator[sqlite3.Connection]:
        """Open one short-lived connection with explicit commit/rollback."""
        connection = sqlite3.connect(self.db_path)
        connection.row_factory = sqlite3.Row
        try:
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def initialize(self) -> None:
        """Create the WAL database, table, indexes, and append-only triggers."""
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        with self._connection() as connection:
            connection.execute("PRAGMA journal_mode=WAL")
            connection.executescript(_SCHEMA)

    def save(self, record: AuditRecord) -> None:
        """Append one record; a duplicate `run_id` fails closed.

        Raises:
            DuplicateRunError: If `record.run_id` already exists.
        """
        payload = canonical_record_json(record)
        digest = hashlib.sha256(payload.encode("utf-8")).hexdigest()
        try:
            with self._connection() as connection:
                connection.execute(
                    """
                    INSERT INTO audit_runs (
                        run_id, correlation_id, company_id, created_at, status,
                        human_review_required, execution_mode,
                        audit_record_json, record_sha256
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        record.run_id,
                        record.trace.correlation_id,
                        record.bundle.company_id,
                        record.created_at.isoformat(),
                        record.trace.status,
                        int(record.trace.human_review_required),
                        record.execution_mode.value,
                        payload,
                        digest,
                    ),
                )
        except sqlite3.IntegrityError as exc:
            raise DuplicateRunError(
                f"audit record {record.run_id!r} already exists; append-only store "
                "rejects replacement."
            ) from exc

    def get(self, run_id: str) -> AuditRecord:
        """Return one verified record, or raise when it is missing or tampered.

        Raises:
            RecordNotFoundError: If `run_id` does not exist.
            AuditIntegrityError: If the stored JSON, digest, or indexed columns
                do not match the verified envelope.
        """
        with self._connection() as connection:
            row = connection.execute(
                "SELECT * FROM audit_runs WHERE run_id = ?", (run_id,)
            ).fetchone()
        if row is None:
            raise RecordNotFoundError(f"audit record {run_id!r} not found.")
        return self._verify_row(row)

    def list_runs(
        self,
        status_filter: str | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> list[AuditRecord]:
        """Return verified records ordered by `created_at` descending.

        Args:
            status_filter: Optional `success`, `escalate`, or `incomplete`.
            limit: Maximum records to return (1..1000).
            offset: Number of records to skip (>= 0).

        Raises:
            ValueError: If the filter, limit, or offset is invalid.
            AuditIntegrityError: If any returned record fails verification.
        """
        if status_filter is not None and status_filter not in VALID_STATUSES:
            raise ValueError(
                f"`status_filter` must be one of {sorted(VALID_STATUSES)} or None; "
                f"got {status_filter!r}."
            )
        if not 1 <= limit <= 1000:
            raise ValueError(f"`limit` must be within [1, 1000]; got {limit!r}.")
        if offset < 0:
            raise ValueError(f"`offset` must be >= 0; got {offset!r}.")

        query = "SELECT * FROM audit_runs"
        parameters: list[object] = []
        if status_filter is not None:
            query += " WHERE status = ?"
            parameters.append(status_filter)
        query += " ORDER BY created_at DESC, run_id ASC LIMIT ? OFFSET ?"
        parameters.extend([limit, offset])

        with self._connection() as connection:
            rows = connection.execute(query, parameters).fetchall()
        return [self._verify_row(row) for row in rows]

    def count_runs(self) -> int:
        """Return the number of persisted records (read-only readiness probe)."""
        with self._connection() as connection:
            row = connection.execute("SELECT COUNT(*) AS count FROM audit_runs").fetchone()
        return int(row["count"])

    def verify_integrity(self, run_id: str) -> bool:
        """Verify one stored record; return True or raise on failure."""
        self.get(run_id)
        return True

    def _verify_row(self, row: sqlite3.Row) -> AuditRecord:
        """Recompute and check the digest, envelope, and indexed columns."""
        payload = row["audit_record_json"]
        stored_digest = row["record_sha256"]
        if hashlib.sha256(payload.encode("utf-8")).hexdigest() != stored_digest:
            raise AuditIntegrityError(
                f"record digest mismatch for run {row['run_id']!r}; stored data was tampered."
            )
        try:
            record = AuditRecord.model_validate_json(payload)
        except ValidationError as exc:
            raise AuditIntegrityError(
                f"stored audit record {row['run_id']!r} is malformed."
            ) from exc
        if canonical_record_json(record) != payload:
            raise AuditIntegrityError(
                f"stored audit record {row['run_id']!r} is not canonical JSON."
            )
        expected_columns = {
            "run_id": record.run_id,
            "correlation_id": record.trace.correlation_id,
            "company_id": record.bundle.company_id,
            "created_at": record.created_at.isoformat(),
            "status": record.trace.status,
            "human_review_required": int(record.trace.human_review_required),
            "execution_mode": record.execution_mode.value,
        }
        for column, expected in expected_columns.items():
            if row[column] != expected:
                raise AuditIntegrityError(
                    f"indexed column {column!r} does not match the stored record "
                    f"for run {record.run_id!r}."
                )
        return record
