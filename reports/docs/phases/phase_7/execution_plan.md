# Phase 7 — Integration & Documentation Close-Out · Execution Plan

**Status:** Stage 5 ✅ Passed (2026-12-19) with owner sign-off — Phase 7 closed 2026-12-19.
**Planning baseline:** 2026-12-14 (all Phase 7 decisions approved/acknowledged; Phase 6 signed off).
**Phase Implementation Plan:** [`implementation_plan.md`](implementation_plan.md)

---

## 1. Purpose and Execution Discipline

This plan answers: *Given what has already been decided, exactly how do we implement and verify Phase 7 without losing control?*

It translates the approved decisions (`D7-01` through `D7-04`) into a sequential, gated execution sequence. It does not introduce new decisions. If a stage reveals a material gap not covered by the approved decisions, execution stops and returns to the implementation plan through the change-management workflow.

**What this plan owns:** phase-level stage sequence, inter-stage gates, selective falsification, and phase sign-off.
**What feature work owns:** P7-01 and P7-02 have no SDD packages; their scope, acceptance evidence, and boundaries are defined in `implementation_plan.md` §3–§4 and in the stage records below.

---

## 2. Execution Preconditions

Confirm before Stage 0 begins:

- [x] All Phase 7 decisions (`D7-01` through `D7-04`) have recorded approval/acknowledgement in `implementation_plan.md`.
- [x] Phase 6 sign-off is on record (`phase_6/stages_evidence.md` Stage 8 gate, 2026-12-14).
- [x] Phase 6 baseline confirmed: `656 passed, 2 skipped, 90.24%` coverage; Ruff, Pyright, module-size clean.
- [x] `artifacts/promoted_model_bundle.joblib` present; `Tier1ModelService` loads cleanly.
- [x] Both sample presets (`sme-manufacturing-stable`, `sme-retail-stressed`) present in `src/assessment/sample_profiles.json`.
- [x] `src/dashboard/data/replay_verdicts.json` present and valid.
- [x] Required invariants (`INV-1` through `INV-10`) unchanged and verifiable from current source.
- [x] No `GEMINI_API_KEY` or `GROQ_API_KEY` committed to any tracked file.

---

## 3. Approved Feature Set & Stage Mapping

P7-01 and P7-02 are work packages, not feature SDDs. No `spec.md` / `plan.md` / `tasks.md` packages exist or are required — scope and acceptance evidence are governed by `implementation_plan.md` §3–§4 and the stage records below.

| Work Package | Description | Stage(s) | Dependencies | Status |
| --- | --- | --- | --- | --- |
| **P7-01** | End-to-End Acceptance Validation | 1 | Phase 0–6 artifacts; sample presets; replay verdicts | ✅ Complete (Stage 1 passed 2026-12-17; CLI replay gap disclosed) |
| **P7-02** | Documentation Close-Out & Repository Hygiene | 2–4 | P7-01 gate passed; D7-02 (branch protection); D7-03 (dashboard container) | In progress (Stages 2–3 passed 2026-12-18; Stage 4 passed 2026-12-19) |

P7-01 must pass its gate before documentation close-out begins. Stage 4 (dashboard containerization, D7-03) is an independent deliverable within P7-02 but is sequenced last because it introduces the only new build artifact and should not block the documentation stages if it encounters an unexpected issue.

---

## 4. Stage Index

| Stage | Name | Gate (one line) | Falsification |
| --- | --- | --- | --- |
| 0 | Pre-Implementation Verification | Baseline suite passes; all preconditions confirmed; no unresolved prior-phase conflicts. | — |
| 1 | End-to-End Acceptance Validation | Both offline replay scenarios produce a persisted `AuditRecord`, byte-identical reconstruction, and observable evidence for each Blueprint AC-1 through AC-10. | Tamper one `AuditRecord` in the store; confirm read raises `AuditIntegrityError` and reconstruction returns nothing unverified. |
| 2 | Documentation Reconciliation | `README.md`, `implementation_roadmap.md`, `challenges_and_solutions_guide.md`, and `blueprint.md` match the implemented system; operational runbook present and accurate. | — |
| 3 | Repository Hygiene | `main.py` and `docker-compose.yaml` placeholders resolved; roadmap date typo corrected; branch protection actioned by owner. | — |
| 4 | Dashboard Containerization | Dashboard image builds clean; `docker compose up` starts both services; lean Tier 1 image unchanged; container integration tests pass. | Confirm `import jinja2` and `import src.dashboard` both fail inside the Tier 1 container. |
| 5 | Phase Validation, ADR Consolidation & Sign-Off | All stages passed; full suite green; PIR rows completed; all Blueprint acceptance criteria evidenced; phase exit criteria satisfied. | — |

---

## 5. Feature-Level SDD Integration

Phase 7 contains no feature SDD packages. The execution plan is the sole sequencing and gating authority for both work packages. The implementation plan (`implementation_plan.md`) remains the decision authority.

```
implementation_plan.md   →  approved decisions, scope, constraints
execution_plan.md        →  stage gates, sequencing, selective falsification
stages_evidence.md       →  observed outcomes, actual check results, sign-off
```

---

## 6. Implementation Stages

---

### Stage 0 — Pre-Implementation Verification & Dependency Check

**Goal:** Confirm the Phase 6 close state is intact and every Phase 7 precondition is satisfied before any work begins.

**Actions:**
1. Run `uv run pytest -q`, `uv run ruff check .`, `uv run pyright`, and `uv run python scripts/check_module_size.py`; record exact output.
2. Confirm `656 passed, 2 skipped` (document any delta with cause).
3. Confirm `artifacts/promoted_model_bundle.joblib` present; `Tier1ModelService` loads and reports Brier `0.020766` / AUC `0.9595`.
4. Confirm `src/assessment/sample_profiles.json` contains both presets; `src/dashboard/data/replay_verdicts.json` present and loads without error.
5. Confirm all §2 preconditions checked and recorded; confirm no GEMINI/GROQ key in any tracked file.

**Inputs / Dependencies:** Phase 6 close at commit `3f8da5a`; `implementation_plan.md` with all decisions approved.

**ADR Implements/Amends:** None.

**Gate:** `pytest` passes (≥ 656 passed, 2 skipped), Ruff/Pyright/module-size clean; all §2 preconditions confirmed; no Phase 7 work has begun.

**Gate status:** ✅ Passed 2026-12-17 — `656 passed, 2 skipped, 90.24%`; Ruff/Pyright/module-size clean; all §2 preconditions confirmed. Full evidence in [`stages_evidence.md`](stages_evidence.md).

---

### Stage 1 — End-to-End Acceptance Validation (P7-01)

**Goal:** Demonstrate that the integrated system satisfies all ten Blueprint acceptance criteria with observable evidence, using the two checked-in offline replay presets (D7-01 Option A). No new code is written; this stage runs the existing system and records what it produces.

**Actions:**
1. Run `uv run python -m src.assessment.cli assess sme-manufacturing-stable --db <tmp_path>` (happy path preset); record the run ID, status (`success`), and `report_sha256`.
2. Run `uv run python -m src.assessment.cli reconstruct <run_id> --db <tmp_path>`; confirm markdown hashes to the stored `report_sha256` (AC-9: auditability; AC-7: deterministic reconciliation).
3. Run `uv run python -m src.assessment.cli assess sme-retail-stressed --db <tmp_path>`; record the run ID, status (`escalate`), divergence score, and escalation reasons (AC-8: human boundary).
4. Inspect the persisted `AuditRecord` JSON for both runs; confirm `execution_mode` badges, `VersionManifest` pins, INV-10 notice present (AC-3: contract enforcement; AC-8: human boundary).
5. Run the focused acceptance test selection — `tests/unit/test_assessment_orchestrator.py`, `tests/unit/test_audit_store.py`, `tests/unit/test_dashboard_security.py`, `tests/unit/test_dashboard_api.py` — and record pass counts (AC-1: boundary integrity; AC-2: single channel; AC-6: bounded execution; AC-10: quality gates).
6. Reference the existing 110 mock-transport tests (`tests/`) for AC-5 (resilience) and the Phase 5 `tier3-golden-v3` scorecard for AC-4 (Tier 3 promotion gate mechanism). No re-run is required; record the prior evidence references with their source commits.
7. Record Gate 4 not-passed status prominently — the Tier 3 divergence gate mechanism is demonstrated, but no promotion-ready live candidate exists.
8. Tabulate evidence per AC-1 through AC-10 in `stages_evidence.md`.

**Inputs / Dependencies:** Stage 0 gate passed; `src/assessment/sample_profiles.json`; `src/dashboard/data/replay_verdicts.json`; `artifacts/promoted_model_bundle.joblib`.

**ADR Implements/Amends:** None — this stage verifies existing implementations only.

**Falsification:** After step 1, use `sqlite3` to overwrite one byte of `audit_record_json` in the store, then re-run `reconstruct`; confirm `AuditIntegrityError` is raised and no unverified report content is returned. This validates the tamper-detection path (AC-9) in one controlled failure.

**Gate:** Both offline replay runs produce a persisted, reconstructible `AuditRecord`; evidence is recorded for each of AC-1 through AC-10 (references to existing test evidence are acceptable for AC-4/AC-5 where re-running would add no new information); Gate 4 residual disclosed; `stages_evidence.md` row complete.

**Gate status:** ✅ Passed 2026-12-17 — `sme-manufacturing-stable` `success` and `sme-retail-stressed` `escalate` persisted/reconstructed byte-identically via owner-approved dashboard API replay path; tamper falsification raised `AuditIntegrityError`; AC-1–AC-10 tabulated; Gate 4 not-passed disclosed. CLI `assess --mode offline_replay` defect recorded as a finding (no code changed). Full evidence in [`stages_evidence.md`](stages_evidence.md).

---

### Stage 2 — Documentation Reconciliation (P7-02 part 1)

**Goal:** Every documentation artifact matches the implemented system; no stale claims, stale statuses, or removed components remain visible to a new reader.

**Actions:**

**README.md:**
1. Update phase status table: Phases 5 and 6 from `*Pending*` to `Complete` with their close dates.
2. Remove `Pydantic AI` badge (package absent from `pyproject.toml`).
3. Remove `Data Scientist Agent` / `Financial Analyst Agent` boxes from the architecture diagram (removed in Phase 4).
4. Add `src/assessment/`, `src/dashboard/` to the project structure section.
5. Update the "Getting Started" section to reference the CLI and dashboard (replace any stale placeholder instructions).

**`implementation_roadmap.md`:**
6. Correct the Phase 6 date typo (`2026-14-09` → `2026-12-14`).
7. Update Phase 7 status from "Not started" to "In progress" (update to "Complete" at Stage 5).

**`challenges_and_solutions_guide.md`:**
8. Update entries where the anticipated failure was encountered and resolved: at minimum, entry §3 (HF fallback failure → Groq pivot, resolved Phase 3 / ADR-034); entry §5 (temperature regression test, implemented Phase 4/5); entry §6 (ungrounded figures, grounding qualification Phase 5). Mark each as `Status: Encountered & Resolved` with a one-line evidence reference.

**`blueprint.md`:**
9. Read through §§1–12; confirm no discrepancy with the implemented system. If a discrepancy is found, record it and surface for resolution before marking this action complete. No proactive edits unless a confirmed discrepancy is found.

**Operational runbook (`reports/docs/runbooks/operations.md`):**
10. Create the runbook covering (D7-04): environment setup (`uv sync --frozen`); starting Tier 1 (`docker run` or `uv run uvicorn src.tier1_ml.app:app`); running a sample assessment via CLI offline replay; starting the dashboard (`uv run uvicorn src.dashboard.app:app`); verifying a stored audit record via CLI `reconstruct`; governance disclosures (A-04 CV Brier `0.022884`, Gate 4 not passed, INV-10, D6-05a limitation); known limitations (DVC clean-clone unverified, `main` unprotected until D7-02 actioned, live pacing unmeasured).

**Inputs / Dependencies:** Stage 1 gate passed; all Phase 0–6 close records.

**ADR Implements/Amends:** None.

**Gate:** `README.md` phase statuses current, stale badge and diagram boxes removed, new modules present; roadmap date typo corrected; at least three `challenges_and_solutions_guide.md` entries updated to `Encountered & Resolved`; `blueprint.md` confirmed with no unresolved discrepancy; `operations.md` created and covers all D7-04 scope items.

**Gate status:** ✅ Passed 2026-12-18 — README reconciled (Phases 5–6 Complete with close dates, Phase 7 In progress; stale Pydantic AI/DeepEval claims and agent diagram boxes removed; `src/assessment/` and `src/dashboard/` documented; Getting Started covers CLI/dashboard/audit verification). Roadmap typo `2026-14-09` → `2026-12-14` corrected and Phase 7 marked In Progress. Four challenge-guide entries (§3–§6) updated to `Encountered & Resolved` with evidence. `blueprint.md` §§1–12 confirmed with no discrepancy (unchanged). `operations.md` created covering D7-04 (setup, Tier 1, dashboard, offline replay via verified dashboard/API path, audit verification, A-04/Gate 4/INV-10/D6-05a disclosures, DVC/`main`/pacing limitations) and discloses the standalone CLI replay defect. Documentation-only; no code changed. Full evidence in [`stages_evidence.md`](stages_evidence.md).

---

### Stage 3 — Repository Hygiene (P7-02 part 2)

**Goal:** Remaining placeholders resolved; `main.py` has a documented role; `docker-compose.yaml` is wired for the Tier 1 service; branch protection actioned.

**Actions:**
1. `main.py` — either wire a minimal entry point (e.g. a `--help` dispatcher that lists available CLI commands) or update its docstring to explicitly document its role as a placeholder with a pointer to the CLI and dashboard entrypoints. No new functionality required; the choice is whichever is simpler and clearer.
2. `docker-compose.yaml` — add a `tier1` service definition pointing to the existing Tier 1 image (`src.tier1_ml.app:app`, port `8000`, mounts `artifacts/`). The `dashboard` service definition is deferred to Stage 4. Leave a commented stub for the dashboard service.
3. Owner actions `main` branch protection in GitHub repository settings (D7-02 Option 1: `quality`, `test`, and `docker` jobs required). Record the confirmation in `stages_evidence.md`. This is an external action; Stage 3 cannot be completed until it is confirmed.

**Inputs / Dependencies:** Stage 2 gate passed; existing `Dockerfile` and `docker-compose.yaml`; GitHub repository settings access.

**ADR Implements/Amends:** None — D7-02 is a repository governance decision recorded in the implementation plan, not an architectural decision requiring a new ADR.

**Gate:** `main.py` no longer an empty docstring — either a runnable dispatcher or explicit documented placeholder; `docker-compose.yaml` has a working `tier1` service definition; branch protection confirmed active on `main` with all three CI jobs required.

**Gate status:** ✅ Passed 2026-12-18 — `main.py` is a documented placeholder printing supported entry points; `docker-compose.yaml` defines a working `tier1` service (validated healthy via `docker compose run -p 18000:8000`, `/predict` 200, malformed 422; local 8000 occupied by unrelated project); `main` branch protection active with `Code Quality & Module Size`, `Test Suite & Adversarial Gate`, and `Docker Build Verification & Container Tests` required and `enforce_admins=true`; Ruff, Pyright, module-size checks clean. Full evidence in [`stages_evidence.md`](stages_evidence.md).

---

### Stage 4 — Dashboard Containerization (P7-02 part 3, D7-03)

**Goal:** A second Docker image (`acras-dashboard`) runs the FastAPI + Jinja2 dashboard; `docker-compose.yaml` defines both `tier1` and `dashboard` services; the lean Tier 1 image is byte-unchanged; container integration tests cover the dashboard boundary.

**Actions:**
1. Add a second multi-stage build target to `Dockerfile` (or a separate `Dockerfile.dashboard`) that installs `--group tier3 --group dashboard` on top of the base dependencies and runs `uvicorn src.dashboard.app:app --host 0.0.0.0 --port 8080` as a non-root user.
2. Update `docker-compose.yaml` with the `dashboard` service: image `acras-dashboard`, port `8080`, depends on `tier1`, mounts `artifacts/` (read-only for the audit DB path). Remove the stub comment from Stage 3.
3. Add dashboard container health assertions to `tests/integration/test_container.py`: image builds without error; `GET /health` returns `200` with governance fields present; `import jinja2` succeeds inside the dashboard image; `import jinja2` and `import src.dashboard` both fail inside the Tier 1 image (boundary enforcement).
4. Run the full test suite including the new container tests; record counts.

**Inputs / Dependencies:** Stage 3 gate passed; existing `Dockerfile`, `src/dashboard/app.py`, `pyproject.toml` dependency groups; `docker-compose.yaml` with `tier1` service from Stage 3.

**ADR Implements/Amends:** None — D7-03 is recorded in the implementation plan. This stage does not qualify for a new ADR (straightforward container packaging, not a surprising or hard-to-reverse architectural decision).

**Falsification:** After building both images, run `docker run --rm acras-tier1 python -c "import jinja2"` and confirm it raises `ModuleNotFoundError`; then run `docker run --rm acras-dashboard python -c "import jinja2"` and confirm it succeeds. This confirms the packaging boundary (ADR-010 / ADR-022) holds after the new image is added.

**Gate:** Dashboard image builds and `GET /health` returns `200`; `docker compose up` starts both services; lean Tier 1 image passes existing container integration tests unchanged; new boundary falsification passes; full test suite green (Ruff, Pyright, module-size, pytest).

**Gate status:** ✅ Passed 2026-12-19 — `Dockerfile.dashboard` (separate image; Tier 1 `Dockerfile` byte-unchanged) builds clean; Compose `dashboard` service up with Tier 1 (dashboard `/health` 200 `ready:true` + governance, root 200, presets API OK; Tier 1 on alt host port locally due to unrelated 8000 occupant); boundary falsification passes both directions; container tests 6/6; full suite 659 passed / 2 skipped / 90.24%, Ruff/Pyright/module-size clean. Full evidence in [`stages_evidence.md`](stages_evidence.md).

---

### Stage 5 — Phase Validation, ADR Consolidation & Sign-Off

**Goal:** Close the loop between decided → built → verified → recorded; confirm the system is in a known state and the repository is portfolio-ready.

**Actions:**
1. Run the full test suite one final time; record exact counts and coverage.
2. Run Ruff, Pyright, and module-size check; record exact output.
3. **ADR three-gate assessment:** evaluate each Stage 1–4 decision against the three gates (hard to reverse; surprising without context; real trade-off). Expected outcome: no new ADRs qualify — dashboard packaging (D7-03) is straightforward container work; branch protection (D7-02) is a repository setting; the runbook (D7-04) is documentation. Record the assessment explicitly rather than asserting "nothing qualifies" without review.
4. Complete the Post-Implementation Review table in `implementation_plan.md` §8: one row per work package (P7-01, P7-02) and per significant action (containerization, branch protection, runbook), comparing expectation against actual.
5. Update `implementation_plan.md` §9 closure checklist to `Verified`.
6. Update `reports/docs/architecture/system_design.md` §2 Phase 7 row with actual deliverables, evidence, and residuals.
7. Update `reports/docs/implementation_roadmap.md` Phase 7 status to `Complete`.
8. Request owner sign-off.

**Inputs / Dependencies:** All prior stage gates passed; `stages_evidence.md` rows complete for Stages 0–4.

**ADR Implements/Amends:** New ADRs only if the three-gate assessment identifies a qualifying decision discovered during implementation. Expected: none.

**Gate:** Full suite green; Ruff/Pyright/module-size clean; PIR complete with no unresolved High-severity findings; ADR three-gate assessment recorded; `system_design.md` Phase 7 row updated; all Blueprint §11 acceptance criteria evidenced in `stages_evidence.md`; Scoping Doc Definition of Done items all satisfied; owner sign-off obtained.

**Gate status:** ✅ Passed 2026-12-19 with owner sign-off — final run 659 passed / 2 skipped / 90.24% (clean first attempt); Ruff/Pyright/module-size clean; PIR complete (no High-severity findings; CLI defect + Gate 4/DVC/D6-05a residuals explicitly accepted); ADR three-gate assessment: no new ADRs qualify; `system_design.md` Phase 7 row Complete; roadmap Phase 7 Complete (closed 2026-12-19); AC-1–AC-10 evidenced. **Owner sign-off recorded 2026-12-19.** Full evidence in [`stages_evidence.md`](stages_evidence.md).

---

## 7. Global Execution Controls & Change Handling

1. **Stop-the-line rule.** Any unexpected test failure, regression, or schema mismatch halts the current stage. Preserve evidence, diagnose root cause, fix, verify, then resume. Never continue past a broken test.
2. **80% rule.** If confidence in a build configuration, Dockerfile behavior, or container dependency resolution falls below 80%, stop and verify empirically before proceeding.
3. **Change management.** If a stage surfaces a material gap not covered by D7-01 through D7-04, halt and return to `implementation_plan.md`:
   ```
   Original decision:
   New evidence:
   Proposed change:
   Impact on downstream stages:
   Recommendation:
   Owner decision:
   ```
4. **Secret hygiene.** No `GEMINI_API_KEY`, `GROQ_API_KEY`, or any credential committed to any tracked file at any point. Standing rule, every stage.
5. **Lean Tier 1 image invariant.** Every stage that touches `Dockerfile` or `pyproject.toml` must re-verify that the existing Tier 1 container tests still pass and that `jinja2` / `src.dashboard` remain absent from the lean image.

---

## 8. Acceptance Evidence Checklist

This checklist maps each Blueprint §11 acceptance criterion to its Phase 7 evidence source. Items already evidenced by prior phases are carried by reference; items requiring Stage 1 runs are marked accordingly.

| AC | Criterion | Evidence Source | Stage |
| --- | --- | --- | --- |
| AC-1 | Boundary integrity: no LLM output reaches Tier 1/2 | Code structure + INV-1/2 assertions in existing test suite | Carried from Phase 4–6 |
| AC-2 | Single channel: all inter-tier data via `EvidenceBundle` | Schema `extra="forbid"`, `frozen=True`; existing contract tests | Carried from Phase 2–6 |
| AC-3 | Contract enforcement: invalid inputs rejected at boundaries | XSS / tamper / schema validation tests; `test_dashboard_security.py` | Carried from Phase 6; Stage 1 inspection |
| AC-4 | Promotion gates demonstrated in both directions | Tier 1: `test_promotion_gate.py` / `test_model_promotion.py`. Tier 3 mechanism: `tier3-golden-v3` scorecard (Gate 4 not passed — disclosed) | Carried from Phase 1 / Phase 5 |
| AC-5 | Resilience: primary outage → fallback, no unhandled failure | 110 deterministic mock-transport tests in existing suite | Carried from Phase 3 |
| AC-6 | Bounded execution: gateway calls, tokens, time, cost within limits | `Tier3Config` bounds, `PacedGatewayCompleter`; existing orchestrator tests | Carried from Phase 4–6 |
| AC-7 | Deterministic reconciliation: divergence and escalation reproducible | `test_assessment_orchestrator.py` byte-identical reconstruction; divergence unit tests | Stage 1 run |
| AC-8 | Human boundary: divergence/escalation routes to HITL; no auto-approval | `sme-retail-stressed` escalation run; INV-10 present in record and UI | Stage 1 run |
| AC-9 | Auditability: trace sufficient for reconstruction without re-run | `sme-manufacturing-stable` reconstruction run + tamper falsification | Stage 1 run |
| AC-10 | Quality gates: lint, types, module size, tests, coverage floor | Full suite + static checks in Stage 0 and Stage 5 | Stage 0 / Stage 5 |

---

## 9. Summary Table & Stage Record

| Stage | Name | Primary Deliverable | ADRs | Gate | Status |
| --- | --- | --- | --- | --- | --- |
| 0 | Pre-Implementation Verification | Confirmed Phase 6 baseline; all preconditions checked | — | Suite green; preconditions confirmed | ✅ Passed 2026-12-17 |
| 1 | End-to-End Acceptance Validation | Per-AC evidence table; tamper falsification record | — | Both presets run; AC-1–10 evidenced; Gate 4 disclosed | ✅ Passed 2026-12-17 |
| 2 | Documentation Reconciliation | Updated README, roadmap, runbook guide, blueprint confirmation | — | Stale artifacts corrected; `operations.md` created | ✅ Passed 2026-12-18 |
| 3 | Repository Hygiene | `main.py` resolved; `docker-compose.yaml` Tier 1 service; branch protection confirmed | — | Placeholders resolved; branch protection active | ✅ Passed 2026-12-18 |
| 4 | Dashboard Containerization | `acras-dashboard` image; `docker-compose.yaml` with both services; container tests | — | Both images build; lean Tier 1 boundary holds; suite green | ✅ Passed 2026-12-19 |
| 5 | Phase Validation & Sign-Off | PIR complete; `system_design.md` Phase 7 row; roadmap updated; owner sign-off | New ADR only if 3-gate assessment qualifies one | All stages passed; exit criteria evidenced; signed off | ✅ Passed 2026-12-19 (owner sign-off recorded) |
