# Phase 5 — Stage Evidence

**Phase:** 5 — Evaluation Harness & Governance Gates
**Status:** Stage 0 passed 2026-12-03; Stages 1–8 not started.
**Authority:** `execution_plan.md` controls the stage sequence and gates; this file records observed stage evidence and outcomes.

## Stage Index

| Stage | Name | Status | Evidence |
| --- | --- | --- | --- |
| 0 | Pre-Implementation Verification & Dependency Check | Passed — 2026-12-03 | This record |
| 1 | Evaluation Evidence & Contract Baseline | Not started | — |
| 2 | Tier 1 Promotion-Path Gate | Not started | — |
| 3 | Tier 3 Offline Evaluation & Threshold Evidence | Not started | — |
| 4 | Tier 3 Candidate Qualification | Not started | — |
| 5 | Grounding Qualification | Not started | — |
| 6 | CI Integration & Regression Verification | Not started | — |
| 7 | Integrated Acceptance & One-Time Independent Falsification | Not started | — |
| 8 | ADR Consolidation & Phase Sign-Off | Not started | — |

## Stage 0 — Pre-Implementation Verification & Dependency Check

**Date:** 2026-12-03
**Owner authorization:** Stage 0 only. The Phase Execution Plan was approved; production implementation is not authorized by this stage.

### Starting state

- Branch: `main`
- Starting commit: `8254f24`
- Working tree: clean before checks.
- No production source, model, runtime configuration, dependency, raw data, or DVC output was changed during verification.

### Verification results

| Check | Command / observation | Result |
| --- | --- | --- |
| Python / uv | `uv --version`; `uv run python --version` | uv `0.8.11`; Python `3.12.10`. |
| DVC availability | `uv run dvc --version` | DVC `3.67.1` is available in the project environment; `dvc` is not on the shell PATH. |
| Lint | `uv run ruff check .` | Passed — “All checks passed!” |
| Type check | `uv run pyright` | Passed — 0 errors, 0 warnings, 0 informations. |
| Full test suite | `uv run pytest tests/ -v` | **402 passed, 5 skipped, 71 warnings, 121.54 s**, exit 0. |
| Container integration tests | `uv run pytest tests/integration/test_container.py -v -rs` after the owner confirmed Docker Engine availability | **3 passed in 15.36 s.** The full-suite run had initially skipped these because Docker daemon was unavailable at that time. |
| Other skips | Full-suite and targeted skip summaries | Live provider smoke skipped because `ACRAS_LIVE_GATEWAY_SMOKE` is unset; one doc-label test is intentionally skipped because the check is covered by contract text. |
| Module-size check | `uv run python scripts/check_module_size.py` | Passed — every file is under the 1,000-line ceiling. |
| GX non-mutation | `tests/unit/test_data_contracts.py::test_build_bankruptcy_suite_does_not_mutate_tracked_suite`, included in full suite | Passed. The full suite left the working tree unchanged; no GX expectation-suite mutation was observed. |
| Post-run working tree | `git status --short` after validation | Clean before this evidence record was written. |

### DVC, data, and CI readiness

| Item | Evidence | Result / limitation |
| --- | --- | --- |
| DVC CLI and graph | `uv run dvc --version`; `uv run dvc dag` | DVC `3.67.1`; graph resolves to `validate → train → evaluate_gate`. No DVC stage was run. |
| DVC state | `uv run dvc status`; `Test-Path dvc.lock`; `Test-Path ..\acras_dvc_remote`; `Test-Path outputs\gate_signal.txt` | No `dvc.lock`; configured sibling remote `../../acras_dvc_remote` is absent; gate signal is absent; `dvc status` reports stage dependencies/outputs changed. Clean-clone reproduction is not established. |
| Raw dataset pin | `Test-Path data\raw\data.csv`; file size and SHA-256 | Local file exists; 11,456,101 bytes; SHA-256 `67BF2E7C75490F7AD3F76BBCE57D49CDC25967CDAB607527B94F944863FA14D8`, matching ADR-011. It remains DVC-tracked, not a normal Git file. |
| DVC documentation consistency | Live `dvc.yaml`, `uv run dvc dag`, its header, and older readiness notes | The live graph has three stages, while the header/older notes say it is not installed and describe `validate → stub_train`. Record the live topology as observed; reconcile stale descriptions before any DVC execution. |
| Required CI status check | Read-only GitHub branch-protection API request | Not verified: unauthenticated request returned HTTP 401. Do not claim a failing workflow blocks merges until repository settings are confirmed. |
| CI workflow | `.github/workflows/ci.yml` | Quality, test, and Docker jobs exist; CI runs `uv run pytest tests/ -v`. It does not run DVC or retrieve the dataset. |

### Governance and discrepancies

- **R-15 / GX mutation:** current code defaults to an ephemeral suite and the non-mutation regression test passed; historical remediation/Phase 4 records still identify the issue as open. Reconcile the historical/current status at Stage 8; do not rewrite history.
- **A-04 / frozen Tier 1 model:** the approved Phase 5 decision is retain/no-retrain. `tier1_calibration_disclosure.md` still says the freeze/retrain decision is pending. Reconcile its status wording at Stage 8. No fresh independent calibration result is claimed.
- **DVC reproducibility:** the remote is absent, there is no lockfile, and the graph status is not clean. No remote provisioning or `dvc repro` was authorized or performed.
- **Merge protection:** required-check settings remain unverified. The plan makes no merge-blocking claim.

### Falsification

No artificial fault was introduced in Stage 0. The evidence-to-repository checks above were used instead. The full-suite GX non-mutation test passed; no suite-induced mutation occurred.

### Gate 0 result — Passed

**Passed 2026-12-03** for the approved offline Phase 5 scope. Baseline checks passed, SDD/decision approvals were recorded, and DVC/CI limitations are explicit. DVC clean-clone reproduction and repository required-check policy remain unverified; no DVC run or merge-blocking claim is made.

**Stage 1 remains unauthorized.** This authorization and Gate 0 closure do not authorize feature implementation, provider calls, remote provisioning, training, artifact promotion, or any later stage.
