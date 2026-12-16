# ACRAS Phase 6 — Dashboard & Audit Layer

**Status:** Phase 6 decisions and both feature SDD packages are approved. Stage 0 / Gate 0 passed 2026-12-11; Stage 1 / Gate 1 passed 2026-12-12; Stage 2 / Gate 2 passed 2026-12-12; Stage 3 / Gate 3 passed 2026-12-12; Stage 4 / Gate 4 passed 2026-12-13; Stage 5 / Gate 5 passed 2026-12-13 (one environmental gap: Docker daemon unavailable); Stage 6 / Gate 6 passed 2026-12-13; Stage 7 / Gate 7 passed 2026-12-14; Stage 8 / Gate 8 passed 2026-12-14 with owner sign-off; **Phase 6 is closed** and Phase 7 may start.

## Feature-Level SDD Integration

```text
reports/docs/phases/phase_6/
├── implementation_plan.md
├── execution_plan.md
├── stages_evidence.md         # Detailed stage records and gate evidence
├── 001-e2e-audit-persistence/
│   ├── spec.md                 # APPROVED 2026-12-11
│   ├── plan.md                 # APPROVED 2026-12-11
│   └── tasks.md                # APPROVED 2026-12-11
└── 002-risk-dashboard-api/
    ├── spec.md                 # APPROVED 2026-12-11
    ├── plan.md                 # APPROVED 2026-12-11
    └── tasks.md                # APPROVED 2026-12-11
```

Feature sequencing: P6-01 establishes the end-to-end pipeline wiring, `AuditRecord` envelope, and SQLite store before P6-02. P6-02 depends on P6-01 and may not be started until P6-01's gate is passed.

Feature lifecycle: `specification → human approval → plan → tasks → implementation → validation`. Plan/tasks are intentionally not drafted until the respective spec is approved and blocking decisions are resolved.

Contents:

- `implementation_plan.md` — approved Phase 6 decisions D6-01…D6-06, current-state audit, accepted feature register, and Post-Implementation Review.
- `execution_plan.md` — sequential stages 0–8, gates, selective falsification, global controls, acceptance evidence, and phase sign-off.
- `stages_evidence.md` — detailed stage records and gate evidence for Stages 0–8.
- `001-e2e-audit-persistence/` — P6-01: end-to-end Tier 1→2→3 orchestrator and immutable trace reconstruction store:
  - `spec.md` — approved dual-block input contract (`94` canonical features + `11` accounting keys), `AuditRecord` envelope, SQLite store, and byte-identical reconstruction requirements.
  - `plan.md` — approved assembly path, `VersionManifest` pins, `AuditStore` WAL + SHA-256 design, and CLI scope.
  - `tasks.md` — P6A-T01…P6A-T07 mapped to contracts, envelope, store, orchestrator, CLI, and validation.
- `002-risk-dashboard-api/` — P6-02: assessment HTTP API, risk manager dashboard, and escalation-state surfacing:
  - `spec.md` — approved API routes, HTML views, execution modes (`live_gateway` / `offline_replay`), security controls, and governance disclosure requirements.
  - `plan.md` — approved FastAPI + Jinja2 app factory, dependency group isolation, replay fixture design, and pacing qualification scope.
  - `tasks.md` — P6B-T01…P6B-T07 mapped to app factory, JSON API, HTML views, replay, disclosures, and validation.

Scope boundary: Phase 6 wires the end-to-end pipeline, makes completed reports deterministically reconstructible from durable storage, and surfaces assessment outcomes through a read-only dashboard and escalation queue. It does not change the frozen Tier 1 model or thresholds, does not modify the Tier 2 Monte Carlo engine, does not add a Tier 3 promotion registry, and does not resolve Gate 4 (which remains not passed from Phase 5). The Tier 1 container stays lean: `jinja2` and the dashboard package are confined to the `dashboard` dependency group and absent from the serving image.

- Stage 0 passed 2026-12-11 with the Phase 5 baseline suite at 531 passed / 5 skipped, Ruff, Pyright, and module-size checks passing; no Phase 6 production code existed; all preconditions including invariant verification and secret-scan confirmed.

- Stage 1 closed 2026-12-12 with Gate 1 passed: `AssessmentRequest` dual-block contract (94 canonical features + 11 accounting keys, A-01 honored), `Tier1Scorer` protocol, `InProcessTier1Scorer`/`HttpTier1Scorer`, and the `v2` assembly path (`run_v2_simulation_pipeline`) are complete; `run_simulation_pipeline` v1 is unchanged; 21 new tests with the full suite at 552 passed / 5 skipped.

- Stage 2 closed 2026-12-12 with Gate 2 passed: `VersionManifest`, `Tier1VersionInfo`, `Tier3VersionInfo`, `AuditRecord` (frozen, `extra="forbid"`, `audit_schema_version="1.0"`), `compute_prompt_digest()`, and `reconstruct_report` with `ReportIntegrityError` are complete; byte-identical reconstruction verified for `success` and `escalate`; SHA-256 mismatch fails closed; `incomplete` returns `None`; `Tier3Trace` schema unchanged; 15 new tests with the full suite at 567 passed / 5 skipped.

- Stage 3 closed 2026-12-12 with Gate 3 passed: `AuditStore` with WAL mode, `BEFORE UPDATE`/`BEFORE DELETE` abort triggers, canonical-JSON SHA-256, indexed lookup, and `list_runs()` is complete; tamper cases (JSON, digest, malformed, non-canonical, indexed-column) all raise `AuditIntegrityError`; `UPDATE`/`DELETE` abort; 20 new tests at 100% coverage with the full suite at 590 passed / 2 skipped (one transient container cold-start in a first run, green on rerun).

- Stage 4 closed 2026-12-13 with Gate 4 passed: `run_assessment` orchestrator (Tier 1 → Tier 2 v2 → `run_tier3`, `AuditRecord` build, `AuditStore` append), `SampleProfile`/`load_sample_profiles()`/`build_request()`, two checked-in synthetic presets (`sme-manufacturing-stable`, `sme-retail-stressed`), and the `assess`/`list`/`reconstruct` CLI are complete; offline assess/list/reconstruct exit 0 without provider keys; `incomplete` path persists and reconstructs correctly; 12 new tests with the full suite at 599 passed / 5 skipped.

- Stage 5 closed 2026-12-13 with Gate 5 passed (one environmental gap): `create_app` factory, lifespan store initialization, `GET /health` with governance disclosures, `LazyTier1Scorer`, `DashboardDependencies`, `jinja2>=3.1` confined to the `dashboard` group, and `Dockerfile` unchanged are complete; `/health` reports readiness and governance without secrets; `jinja2` absent from the frozen lean sync; 7 new tests with the full suite at 606 passed / 5 skipped. Docker image rebuild was not performed because the local daemon was unavailable; lean-dependency isolation is evidenced by frozen `--no-default-groups` sync.

- Stage 6 closed 2026-12-13 with Gate 6 passed: JSON API (`POST /api/v1/assessments`, `GET /api/v1/presets`, `/api/v1/runs`, `/api/v1/runs/{run_id}`, `/trace`, `/reconstruct`), HTML views (home/submission, escalation queue, report detail, trace/reconstruction, error), security headers (CSP, `X-Frame-Options`, `X-Content-Type-Options`, `Referrer-Policy`), and escalation queue with `needs_review` filter are complete; XSS payloads render escaped; integrity mismatches return `422`; no approval field exists in any payload; full suite at 632 passed / 5 skipped.

- Stage 7 closed 2026-12-14 with Gate 7 passed: `OfflineReplayGateway`, `ReplayLibrary`, checked-in `replay_verdicts.json`, `AssessmentExecutor` mode dispatch, `mode_badge` on all run-bearing responses, `OFFLINE REPLAY` page banner, and `PacedGatewayCompleter` (0.0–5.0 s bound) are complete; editing a preset field returns `422 replay_profile_rejected` before Tier 1; `live_gateway` without keys returns `201 incomplete` with `config_or_auth_error` provider evidence; A-04 (`0.022884`), `Gate 4 not passed`, and INV-10 disclosures asserted across views and API payloads; 19 new tests with the full suite at 653 passed / 5 skipped. The authorized `D6-05a` 2-case live qualification was not run because no provider keys were available; `call_delay_s` stays `0.0` and the limitation is recorded.

- Stage 8 closed 2026-12-14 with Gate 8 passed: full validation suite at 656 passed / 2 skipped / 90.24% coverage; Docker container tests 3 passed (daemon available at Stage 8); lean image probes confirm `jinja2` and `dashboard` raise `ModuleNotFoundError` in the Tier 1 image; Ruff/Pyright/module-size clean; PIR completed; ADR three-gate assessment accepted ADR-035 (`AuditRecord` envelope) and ADR-036 (SQLite store), and recorded D6-04 (FastAPI + Jinja2) in the decision log as not ADR-worthy (cheaply reversible, presentation-only); `system_design.md` §2 and §3 updated; Phase 7 entry conditions recorded; owner signed off Phase 6 on 2026-12-14.

Known limitations: `D6-05a` live provider pacing remains unmeasured (no keys available; `call_delay_s=0.0` retained); a real `live_gateway` success path is not exercised in CI (only fail-closed and injected-gateway paths); dashboard/application containerization was deferred to Phase 7; Gate 4 remains not passed (Phase 5 residual, disclosed in the UI).
