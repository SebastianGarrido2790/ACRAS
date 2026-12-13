"""UI-independent assessment CLI (Phase 6 / P6-01 Stage 4).

Governed by:
    P6-01-FR-29: assessment and reconstruction are runnable from a CLI/Python
        path independent of the dashboard, preserving the D6-06 de-scope guard.
    P6-01-FR-15..16: `assess` accepts a checked-in sample preset or a JSON
        profile and needs no DVC data.
    P6-01-FR-30: `list` reads stored records (optionally by status) without
        mutating them.

Commands:
    assess <preset_id|json_path>   run one assessment and persist its audit record
    list [--status STATUS]         list stored runs, newest first
    reconstruct <run_id>           rebuild and print the stored report

Only the append-only `AuditStore` and the Stage 1-3 contracts are used; no
dashboard module is imported. Live execution routes through `GatewayService`
(INV-6). Offline replay fixtures are wired in a later Phase 6 stage; tests may
inject a scripted completer through `main(..., gateway=...)`.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from src.agents.persona_worker import GatewayCompleter
from src.assessment.audit_store import AuditStore, AuditStoreError
from src.assessment.models import AssessmentRequest, ExecutionMode
from src.assessment.orchestrator import run_assessment
from src.assessment.profiles import build_request, load_sample_profiles
from src.assessment.reconstruct import ReconstructionError, reconstruct_report
from src.assessment.tier1_client import (
    InProcessTier1Scorer,
    Tier1Scorer,
    Tier1ScoringError,
)
from src.config.loader import AppConfig, load_params
from src.gateway.service import GatewayService

__all__ = ["build_parser", "main"]


def build_parser() -> argparse.ArgumentParser:
    """Build the `assess` / `list` / `reconstruct` argument parser."""
    parser = argparse.ArgumentParser(
        prog="acras-assessment",
        description="Run and inspect ACRAS credit-risk assessments.",
    )
    parser.add_argument(
        "--db",
        default=None,
        help="Audit database path (defaults to ACRAS_AUDIT_DB or artifacts/audit).",
    )
    parser.add_argument(
        "--params",
        default="params.yaml",
        help="Project params file (default: params.yaml).",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    assess = subparsers.add_parser("assess", help="Run one assessment.")
    assess.add_argument("profile", help="Sample preset id or JSON profile path.")
    assess.add_argument(
        "--mode",
        choices=[mode.value for mode in ExecutionMode],
        default=ExecutionMode.LIVE_GATEWAY.value,
        help="Recorded execution mode (default: live_gateway).",
    )

    list_runs = subparsers.add_parser("list", help="List stored runs.")
    list_runs.add_argument(
        "--status",
        choices=["success", "escalate", "incomplete"],
        default=None,
        help="Filter by outcome status.",
    )
    list_runs.add_argument("--limit", type=int, default=100)
    list_runs.add_argument("--offset", type=int, default=0)

    reconstruct = subparsers.add_parser(
        "reconstruct", help="Rebuild and print a stored report."
    )
    reconstruct.add_argument("run_id")
    return parser


def main(
    argv: Sequence[str] | None = None,
    *,
    scorer: Tier1Scorer | None = None,
    gateway: GatewayCompleter | None = None,
    params: AppConfig | None = None,
) -> int:
    """Run the CLI; returns the process exit code.

    `scorer`, `gateway`, and `params` are injectable so tests can run hermetically
    without provider keys or model artifacts.
    """
    args = build_parser().parse_args(argv)
    try:
        config = params if params is not None else load_params(args.params)
        store = AuditStore(args.db)
        store.initialize()

        if args.command == "assess":
            return _assess(args, config, store, scorer, gateway)
        if args.command == "list":
            return _list(args, store)
        return _reconstruct(args, store)
    except (
        AuditStoreError,
        ReconstructionError,
        Tier1ScoringError,
        ValidationError,
        ValueError,
        OSError,
    ) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


def _assess(
    args: argparse.Namespace,
    config: AppConfig,
    store: AuditStore,
    scorer: Tier1Scorer | None,
    gateway: GatewayCompleter | None,
) -> int:
    """Execute one assessment, persist it, and print the outcome summary."""
    request = _load_request(args.profile, ExecutionMode(args.mode))
    if gateway is None:
        if config.gateway is None:
            raise ValueError("Project configuration has no `gateway` provider pins.")
        gateway = GatewayService(config.gateway)
    run_id = run_assessment(
        request,
        scorer if scorer is not None else InProcessTier1Scorer(),
        store,
        gateway,
        config,
    )
    record = store.get(run_id)
    print(f"run_id: {record.run_id}")
    print(f"status: {record.trace.status}")
    print(f"human_review_required: {record.trace.human_review_required}")
    print(f"execution_mode: {record.execution_mode.value}")
    return 0


def _list(args: argparse.Namespace, store: AuditStore) -> int:
    """Print stored runs without mutating them."""
    records = store.list_runs(args.status, limit=args.limit, offset=args.offset)
    if not records:
        print("no runs found")
        return 0
    for record in records:
        print(
            "\t".join(
                (
                    record.run_id,
                    record.created_at.isoformat(),
                    record.trace.status,
                    record.bundle.company_id,
                    record.execution_mode.value,
                )
            )
        )
    return 0


def _reconstruct(args: argparse.Namespace, store: AuditStore) -> int:
    """Rebuild the stored report and print its Markdown."""
    record = store.get(args.run_id)
    report = reconstruct_report(record)
    if report is None:
        print(f"run {record.run_id} is incomplete; no report exists.")
        return 0
    print(report.markdown)
    return 0


def _load_request(source: str, mode: ExecutionMode) -> AssessmentRequest:
    """Resolve a preset id or JSON profile path into a validated request."""
    path = Path(source)
    if path.is_file():
        payload: Any = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(payload, dict):
            for wrapper in ("request", "profile"):
                if isinstance(payload.get(wrapper), dict):
                    payload = payload[wrapper]
                    break
        if not isinstance(payload, dict):
            raise ValueError(f"JSON profile {source!r} must contain an object.")
        return AssessmentRequest.model_validate(
            {**payload, "execution_mode": mode.value}
        )

    profiles = load_sample_profiles()
    if source not in profiles:
        raise ValueError(
            f"unknown preset {source!r}; available presets: {sorted(profiles)}."
        )
    return build_request(profiles[source], mode)


if __name__ == "__main__":
    raise SystemExit(main())
