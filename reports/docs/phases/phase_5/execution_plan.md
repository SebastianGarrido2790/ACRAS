# Phase 5 — Staged Execution Plan

**Status:** APPROVED — owner approval 2026-12-03. Stages 0–3 / Gates 0–3 passed (Gate 3 re-approved on `tier3-golden-v3` 2026-12-07); Stage 4 closed 2026-12-08 with Gate 4 not passed; Stage 5 / Gate 5 passed 2026-12-09 (grounding qualification completed, no gate added); Stage 6 / Gate 6 passed 2026-12-09 (offline controls wired into CI; `main` verified unprotected); Stage 7 / Gate 7 passed 2026-12-09 (integrated acceptance; one independent Tier 3 fail-open mutation detected and restored); Stage 8 not started.
**Planning baseline:** 2026-12-02; execution-plan approval recorded 2026-12-03.
**Phase decisions:** `implementation_plan.md` D5-01…D5-06 approved/acknowledged; the numerical Tier 3 operating point and grounding-gate decision remain evidence-gated. P5-03's 20-case/$1 stop threshold and P5-04's 10-case/$0.50 qualification budget are approved.
**Feature SDDs:** P5-01…P5-04 spec/plan/tasks approved by 2026-12-03; P5-04 live execution was separately authorized and ran 2026-12-09 within the approved budget.

---

## 1. Purpose and Execution Discipline

This plan converts the approved Phase 5 decisions and accepted feature scope into a sequential, evidence-gated implementation workflow. It controls phase-level order, dependencies, and stage closure. It makes no new architectural decision.

Each stage has one hard gate. No work in the next stage starts while the preceding gate is failed, partial, awaiting approval, or awaiting remediation. A passing stage means its evidence is recorded; it does not authorize work outside that stage.

**Falsification is selective.** Feature stages contain the negative controls required to prove their own behavior. One separate, independent falsification pass is reserved for the integrated result near phase end. Baseline and documentation stages use evidence reconciliation, not artificial code mutations.

**Authority split.** This plan governs the Phase 5 stage sequence and gates. Each feature `spec.md` governs that feature's required behavior; after approval, its `plan.md` and `tasks.md` govern implementation design and task completion. Neither level replaces the other.

---

## 2. Execution Preconditions

All items below must be satisfied before Stage 0 begins. Pending items mean the plan is not yet executable. A checked decision does not imply implementation authorization.

| Precondition | Status at draft |
| --- | --- |
| Phase 4 is closed and its owner sign-off is recorded. | Satisfied — 2026-12-02 |
| Phase 5 decisions D5-01…D5-06 and P5-01…P5-04 scope are approved. | Satisfied — 2026-12-02, subject to the evidence/authorization qualifications recorded in `implementation_plan.md`. |
| This execution plan is approved. | Satisfied — owner approved 2026-12-03. |
| Each feature specification is approved. | Satisfied — P5-01…P5-04 approved. |
| Workspace/tooling readiness and Stage 0 verification scope are approved. | Satisfied — Stage 0 verification and authorized container retest completed 2026-12-03. |
| Feature `plan.md` and `tasks.md` artifacts exist, are approved after their specs, and have no blocking open questions. | Satisfied for P5-01…P5-04. |
| Implementation authorization for production changes is recorded separately. | Pending; Stage 0 is verification only. |

If a precondition is unresolved, Stage 0 or the affected later stage remains open. Do not fill gaps with assumed threshold values, credentials, DVC access, or implicit owner consent.

**Stage-specific blockers carried into execution:** the final Tier 3 scorecard bars are reviewed after Stage 3 evidence; the ≥90% value remains a candidate only. P5-03's provider-evaluation budget is approved as a best-effort aggregate stop threshold; an in-flight overrun is possible and must be recorded, with no promotion-ready result. P5-04's 10-case/$0.50 qualification budget is approved with judge repeatability unmeasured; any actual live run still requires stage authorization. DVC full-reproduction placement and repository required-check policy remain evidence-gated; no remote provisioning or full `dvc repro` is authorized here.

---

## 3. Approved Feature Set & Stage Mapping

Only the four accepted Phase 5 features are executable scope. Feature scope acceptance authorizes SDD drafting, not implementation.

| Feature ID | Feature | Approved SDD location | Required stages | Dependencies | Status |
| --- | --- | --- | --- | --- | --- |
| `P5-01` | Separate, versioned evaluation evidence and harness contract | `001-evaluation-evidence/` | 0, 1, 3, 6, 8 | D5-01; Phase 1 and Phase 4 evidence | Accepted; spec/plan/tasks approved 2026-12-02 |
| `P5-02` | Tier 1 dual-gate promotion control in CI | `002-tier1-promotion-ci-gate/` | 0, 2, 6, 7, 8 | D5-02/D5-03; P5-01 asset semantics | Accepted; spec/plan/tasks approved 2026-12-02 |
| `P5-03` | Tier 3 divergence evaluator and promotion-readiness evidence | `003-tier3-divergence-gate/` | 0, 1, 3, 4, 6, 7, 8 | D5-01/D5-04/D5-05; Phase 4 scorer and fixtures | Accepted; spec/plan/tasks approved 2026-12-02; budget approved; operating point evidence-gated |
| `P5-04` | Qualitative grounding qualification | `004-grounding-qualification/` | 0, 5, 6, 8 | D5-06; P5-01; approved qualification budget | Accepted as qualification only; spec/plan/tasks approved 2026-12-03; live run separately authorized; no release gate approved |

---

### 4. Stage Index

| Stage | Name | Gate (one line) | Falsification |
| --- | --- | --- | --- |
| 0 | Pre-Implementation Verification & Dependency Check | Decisions, SDD approvals, baseline, CI/DVC facts, and all execution budgets are reconciled; no production behavior changed. | Reconcile repository facts against documented claims; no artificial fault. |
| 1 | Evaluation Evidence & Contract Baseline | Separate Tier 1 labeled evidence and Tier 3 expected-outcome cases are versioned, traceable, and validated. | Submit an invalid/ambiguous case record and confirm the contract rejects it. |
| 2 | Tier 1 Promotion-Path Gate | Both passing and failing candidates exercise the real export guard; failure writes no artifact; the test runs in clean CI. | High-AUC/miscalibrated candidate is blocked before export. |
| 3 | Tier 3 Offline Evaluation & Threshold Evidence | Golden-set metrics and an operating-point recommendation are recorded; final gate criteria are owner-approved before they are locked. | Deliberately non-divergent verdict set is rejected by the evaluator. |
| 4 | Tier 3 Candidate Qualification | Approved provider-backed evaluation is versioned and bounded; no candidate is promotion-ready without its required result. | No additional artificial mutation; inspect a deliberately collapsed candidate among the approved evaluation cases. |
| 5 | Grounding Qualification | Approved qualification completes within its call/cost budget and returns evidence plus a recommendation; it adds no gate by itself. | Include an unsupported-claim control and verify the tested check identifies it or reports the miss. |
| 6 | CI Integration & Regression Verification | Offline controls run in CI; failed gates return nonzero; no DVC/data/provider dependency is silently introduced. | No separate mutation; exercise the expected-failure controls through the CI entry point. |
| 7 | Integrated Acceptance & One-Time Independent Falsification | All acceptance evidence passes; one independent controlled fault is detected and fully restored. | One-time scratch mutation of Tier 3 fail-closed propagation; see Stage 7. |
| 8 | ADR Consolidation & Phase Sign-Off | Decisions, implementation, evidence, PIR, residuals, exit criteria, and next-phase entry conditions agree; owner signs off. | Documentation-to-reality audit of closure claims. |

Stages are strictly sequential. If a stage gate requires an owner decision, no later stage starts until that decision is recorded.

---

## 5. Implementation Stages

### Stage 0 — Pre-Implementation Verification & Dependency Check ✅ **PASSED**

**Goal.** Prove that the approved scope and SDDs can be implemented against the repository that exists, without making production changes.

**Actions**

1. Record branch, commit, working-tree state, and local changes. Do not commit, reset, or discard user work.
2. Confirm Phase 4 closure, D5-01…D5-06 decisions, accepted features, this plan's approval, and each SDD's approval state.
3. Run and record the exact CI-equivalent baseline: `uv run ruff check .`, `uv run pyright`, `uv run pytest tests/ -v`, and `uv run python scripts/check_module_size.py`. Record skips, durations, exit codes, and post-run status.
4. Verify the current DVC graph, `.dvc/config`, `dvc.lock` presence/absence, and data availability. Do not provision a remote or run `dvc repro`; record the full-DVC placement as evidence-gated if clean-clone prerequisites are absent.
5. Verify the GX suite test does not mutate `gx/expectations/bankruptcy_data_suite.json`; reconcile R-15 records with the observed result.
6. Confirm the Phase 1 thresholds (`Brier <= 0.030`, `ROC-AUC >= 0.850`) and frozen/no-retrain decision. Do not use this baseline run as a fresh calibration estimate.
7. Confirm whether repository settings require the relevant CI status check before claiming merge blocking. Do not change branch protection in this stage.
8. Before Stages 3–5, ensure the Tier 3 evidence-review protocol and grounding/provider-call budgets are explicitly resolved in approved SDDs. The ≥90% value remains a candidate, not an approved acceptance threshold.

**Inputs / dependencies.** Approved Phase 5 decisions; Phase 4 stage evidence; approved feature SDD package; `params.yaml`; current CI/DVC files.

**ADR Implements/Amends.** None; no new decision.

**Falsification.** No artificial fault. Compare the DVC/GX/A-04/threshold claims in the planning records against source, configuration, and tests. Unreconciled material conflicts fail the gate.

**Gate 0 — Baseline and approvals accepted.** All baseline commands have recorded outcomes; no unexplained working-tree mutation; scope/spec/plan approvals are recorded; DVC and CI limitations are explicit; no production behavior changed.

**Stage 0 Record:** See [`stages_evidence.md`](stages_evidence.md#stage-0--pre-implementation-verification--dependency-check) for commands, results, skips, DVC/GX findings, external-policy limitation, and owner disposition.

**Gate 0 result: PASSED — 2026-12-03.** The plan is owner-approved; baseline checks and the authorized Docker retest are recorded in `stages_evidence.md`. DVC clean-clone reproduction and repository required-check settings remain unverified; full `dvc repro` is not authorized and no merge-blocking claim is made. Gate 0 does not authorize Stage 1 implementation; that still requires separate implementation authorization.

### Stage 1 — Evaluation Evidence & Contract Baseline (P5-01) ✅ **PASSED**

**Goal.** Establish distinct, versioned evidence types for statistical model checks and persona behavior checks.

**Actions**

1. Define the minimal record shape and provenance for Tier 1 synthetic gate-control labels/predictions and Tier 3 company/evidence cases with expected converge/diverge labels. Do not create a fresh Tier 1 quality estimate in this stage.
2. Keep Tier 1 labels separate from synthetic persona labels. Do not compute Brier score from the persona set.
3. Preserve the public dataset caveat and the disclosed selection leakage. Gate-control synthetic arrays are control evidence, not model-quality evidence.
4. Include the Phase 4 SC-01…SC-05 cases as seed/regression inputs where useful; do not label them representative population samples.
5. Add contract and integrity checks for unique case IDs, required labels/provenance, valid schema versions, and explicit expected outcome.

**Inputs / dependencies.** Gate 0; approved P5-01 specification; Phase 1 pinned data contract; Phase 4 fixtures.

**ADR Implements/Amends.** None; no new decision.

**Falsification.** Remove a required label or provide a duplicate/malformed case identifier; verify the evidence contract fails rather than silently omitting the case.

**Gate 1 — Evidence is interpretable and traceable.** Both evidence classes have explicit, distinct semantics, provenance, and version identity; invalid case records are rejected; no population-performance claim is made.

**Stage 1 Record:** See [`stages_evidence.md`](stages_evidence.md#stage-1--evaluation-evidence--contract-baseline) for commands, results, skips, DVC/GX findings, external-policy limitation, and owner disposition.

**Gate 1 result: PASSED — 2026-12-04.** Asset versions, provenance, limitations, and the full Stage 1 record are in `stages_evidence.md`. Gate 1 does not authorize Stage 2 implementation; that still requires separate authorization.

### Stage 2 — Tier 1 Promotion-Path Gate (P5-02) ✅ **PASSED**

**Goal.** Make the existing dual gate's fail-closed behavior observable in clean CI at the artifact-export boundary.

**Actions**

1. Reuse `evaluate_promotion_gate` and `promote_and_export_model`; do not duplicate threshold logic.
2. Construct deterministic, dataset-independent pass/fail controls. The failing candidate must have strong discrimination but fail Brier calibration; the passing control must satisfy both approved thresholds.
3. Assert the failing candidate raises the promotion error and creates no output artifact. Keep MLflow disabled/injected for these tests.
4. Ensure the promotion-path negative control does not depend on local processed parquet, DVC retrieval, model training, or a test skip.
5. Keep the current model, thresholds, and training configuration unchanged.

**Inputs / dependencies.** Gate 1; approved P5-02 specification; existing Phase 1 gate/export functions.

**ADR Implements/Amends.** None; no new decision.

**Falsification.** Run the deliberately high-AUC/miscalibrated candidate through the export path; it must be blocked before artifact creation. Retain a passing control to prove the gate is not permanently closed.

**Gate 2 — Tier 1 control is CI-executable.** Pass and fail controls exercise the production export guard; the failing path creates no artifact; the test is collected and executed in a clean CI environment.

**Gate 2 result: PASSED — 2026-12-04.** Local controls pass and GitHub Actions run `47430533805` completed successfully (Code Quality, Test Suite, Docker). Required-check/branch-protection policy remains unverified.

### Stage 3 — Tier 3 Offline Evaluation & Threshold Evidence (P5-01/P5-03) ✅ **PASSED**

**Goal.** Score expected-converge and engineered-diverge cases using the production deterministic divergence/escalation functions, then return evidence for the still-provisional operating point.

**Actions**

1. Implement the offline evaluator over versioned Tier 3 evidence and recorded structured verdicts. No provider call occurs in this stage.
2. Report case-level divergence, expected label, threshold outcome, and false escalation on expected-converge cases. Define the denominator for each reported rate in the SDD.
3. Preserve the approved divergence function, confidence-weighted inputs, and `>=` boundary. Keep the `.50` divergence and `.30` confidence values provisional until the evidence and owner review.
4. Use ≥90% engineered-divergence detection only as a candidate metric for this evaluation; do not encode it as a final pass bar. Return the scorecard and operating-point recommendation for owner review.
5. If there is no acceptable operating point under the reviewed criteria, stop and return to the owner; do not weaken tests or choose a threshold solely to make CI green.

**Inputs / dependencies.** Gate 1; approved P5-03 specification; Phase 4 production convergence code and fixtures.

**ADR Implements/Amends.** None; no new decision.

**Falsification.** Feed a deliberately non-divergent verdict set into the promotion-readiness evaluator; it must not be declared ready. Do not call a provider.

**Gate 3 — Evidence reviewed, criterion locked.** The scorecard and false-escalation results are reproducible; the owner has recorded the final metric bar and operating-point disposition. Until then the stage is blocked from final gate activation.

**Stage 3 status: PASSED — Gate 3 closed 2026-12-05.** Offline evaluator and deterministic scorecard are in `scripts/tier3_evaluation.py` with 14 focused tests; the full suite is 454 passed / 5 skipped. The owner approved the `0.50` operating point and the authored-set bars: 7/7 expected-diverge detection and 0/13 divergence false escalation. The separation is bounded by SC-13 (`0.500000`) and SC-14 (`0.496667`) and is not a population claim. Stage 4 still requires separate explicit authorization. See [`stages_evidence.md`](stages_evidence.md#stage-3--tier-3-offline-evaluation--threshold-evidence-p5-01p5-03).

**Remediation status (2026-12-07):** The owner approved a golden-set grounding remediation (`001-evaluation-evidence/golden-set-remediation-proposal.md`). Six engineered-diverge cases were re-authored as `tier3-golden-v2`; the offline scorecard reported 7/7 detection and 0/13 false escalation at `0.50`, and the owner re-approved Gate 3 on v2 (`stages_evidence.md`). A live-robustness review then found the v2 SC-13/SC-14 boundary differed only by an authored `0.02` lean, so the owner authorized `tier3-golden-v3`: SC-13 was strengthened to a clear divergence and SC-14 to a clear convergence. The v3 offline scorecard reports 7/7 detection and 0/13 false escalation with a `0.30` margin, and the owner re-approved Gate 3 on v3 on 2026-12-07. The owner then authorized the versioned `tier3-prompts-v2` candidate revision (shared lean calibration plus per-persona decision rubrics); the authorized 2026-12-08 live run completed 20/20 on `tier3-golden-v3` at commit `b40c448` with known cost `$0.028489`, but detected 5/7 expected-diverge cases, falsely escalated SC-16, and used fallback on 12 cases. A paced rerun at `ee168c6` (`--call-delay-s 15`) reported 5/7 detection and 0/13 false escalation but fallback on 14/20, so Gate 4 remains unpassed. Authorized Groq-primary swaps at `205d502`/`343d2de` aborted incomplete (Groq `gpt-oss-20b` intermittently returns `invalid_provider_response`; `fallback_used` route-label fixed at `343d2de`), and a Gemini-primary rerun at `343d2de` stopped at SC-04 on a 60s time breach with fallback. With free-tier credentials only, a clean primary-only run is not currently achievable; any further candidate change or live run requires separate owner authorization.

### Stage 4 — Tier 3 Candidate Qualification (P5-03) — **CLOSED 2026-12-08 (Gate 4 not passed)**

**Goal.** Produce a versioned behavioral evaluation for a candidate prompt/model configuration before calling it promotion-ready.

**Actions**

1. Run only after the P5-03 specification defines the candidate identity, case subset, provider/model pins, maximum calls/tokens, cost cap, timeout, stop conditions, and evidence format, and the owner separately authorizes the run.
2. Route every model call through the existing gateway. Use synthetic/public evidence only. No calls in normal PR CI.
3. Record case-set version, prompt/config and provider/model versions, verdicts, divergences, detected/false escalation counts, gateway errors, calls/tokens/cost, and unknown-cost outcomes.
4. Treat results as candidate-specific evidence; they do not authorize model/provider changes or serving promotion.

**Inputs / dependencies.** Gate 3; approved P5-03 SDD and run budget; authorized credentials/call window.

**ADR Implements/Amends.** None; no new decision.

**Falsification.** The approved golden cases include a non-divergent negative control; candidate evaluation must mark it not promotion-ready. This is part of the qualification, not an additional independent mutation pass.

**Gate 4 — Candidate qualification is bounded and attributable.** Evaluation metadata is complete, limits were respected, the non-divergent control is rejected, and any failure/unknown cost is surfaced. Otherwise no promotion-ready result is recorded.

**Stage 4 status: CLOSED 2026-12-08; Gate 4 not passed (candidate not promotion-ready; no clean primary-only run achievable on free-tier credentials).** `scripts/evaluate_tier3_candidate.py` provides the versioned, gateway-routed runner and a default no-call plan; 20 offline fake-gateway tests cover success, failure, fallback, unknown cost, per-case limits, aggregate stop, refusal, sanitization, and bounded pacing. The authorized live run completed 20/20 cases with 60 gateway calls, no fallback, no unknown cost, and `$0.0300266` known cost; it detected `0/7` expected-diverge cases and recorded no promotion-ready result. Gate 4 is evaluated as bounded and attributable, but not passed. The subsequent golden-set grounding review found six of the seven expected-diverge cases were not evidence-grounded, so the v1 `0/7` result is not clean candidate evidence; see the Stage 3 remediation record. The owner separately authorized a v2 re-run on 2026-12-07 under the same `$1.00` stop; it stopped fail-closed at `cost_unknown` after 6 cases (5 complete, 1 incomplete) with fallback use and is **not** candidate qualification evidence. Gate 4 remains not passed. Stage 4 was closed 2026-12-08 by owner decision after the credential/provider limits were established (see the Stage 4 closure record in `stages_evidence.md`); reopening requires new authorization and a basis capable of a clean primary-only run. See [`stages_evidence.md`](stages_evidence.md#stage-4--tier-3-candidate-runner-implementation-p5-03).

### Stage 5 — Qualitative Grounding Qualification (P5-04) ✅ **PASSED**

**Goal.** Determine whether a qualitative grounding check adds enough measured value to justify a future release gate; do not implement the gate in this stage.

**Actions**

1. Start only after the approved P5-04 SDD fixes synthetic claim cases, case count, expected support labels, judge model/version, gateway-call budget, cost cap, and stop conditions.
2. Compare deterministic claim checking with the proposed gateway-routed judge on supported and unsupported claims.
3. Report misses, false flags, repeatability, unknown-cost handling, latency, and cost. Keep judge input untrusted and give it no tools or decision authority.
4. Do not use a judge for divergence, escalation, or loan decisions. Do not add a mandatory grounding CI/promotion gate.
5. Return the result and a recommendation to the owner. A future release gate requires a separate decision and approved SDD change.

**Inputs / dependencies.** Gate 1; approved P5-04 SDD and provider-call budget; gateway qualification evidence.

**ADR Implements/Amends.** None; no new decision.

**Falsification.** Include a synthetic rationale containing a clearly unsupported claim. The qualification must record whether each candidate check catches or misses it; do not turn one case into a quality-rate claim.

**Gate 5 — Qualification completed or explicitly stopped.** Budget and stop conditions are respected; limitations and results are recorded; the owner receives the evidence. No release gate is introduced.

### Stage 6 — CI Integration & Regression Verification (P5-02/P5-03) ✅ **PASSED**

**Goal.** Wire the offline Tier 1 and Tier 3 controls into regular CI so failed controls return a failing status.

**Actions**

1. Add the approved offline evaluator checks to the existing CI test path; keep routine CI independent of provider credentials and DVC remote access.
2. Ensure Tier 1 and Tier 3 negative controls are mandatory collected tests and cannot silently skip in a clean checkout.
3. Confirm failed evaluator outcomes propagate to nonzero CI status. A merge-blocking claim is allowed only if the repository confirms the relevant status check is required.
4. Retain the existing Great Expectations failure-control test and verify the tracked expectation suite remains unchanged after the suite.
5. Do not run full `dvc repro`; its placement remains evidence-gated and requires separate authorization and data access.
6. Run the complete agreed validation suite and record exact commands, results, skips, timings, and working-tree effects.

**Inputs / dependencies.** Gates 2–5; approved feature plans/tasks; accepted metric criteria; current CI workflow.

**ADR Implements/Amends.** None; no new decision.

**Falsification.** Exercise the expected-failure controls through the CI entry point. No additional source mutation is introduced here; the independent challenge is reserved for Stage 7.

**Gate 6 — CI behavior is observable.** Offline controls execute without data/provider dependencies, failing controls return nonzero, GX tests do not mutate tracked files, and branch-protection claims match verified repository settings.

### Stage 7 — Integrated Acceptance & One-Time Independent Falsification ✅ **PASSED**

**Goal.** Verify the accepted feature set as one system and independently challenge the novel Tier 3 fail-closed boundary.

**Actions**

1. Run the full CI-equivalent suite, static checks, module-size check, and all offline acceptance/evaluation cases.
2. Verify P5-02 pass/block behavior, P5-03 expected-diverge/expected-converge scorecard, provider-backed evidence (if authorized), and P5-04 qualification record (if executed).
3. Independently review the acceptance path in a fresh context. In a scratch copy, introduce exactly one controlled mutation that bypasses the Tier 3 non-divergent rejection; confirm the required negative-control test/CI check fails; restore the original and re-run green.
4. Record the selected mutation, observed failure, restoration, and clean final diff. Do not commit the mutation.
5. Tier 1's separate high-AUC/miscalibrated control is already tested directly at Stage 2; do not repeat the same mutation mechanically.

**Inputs / dependencies.** Gates 0–6; approved SDDs; acceptance evidence checklist.

**ADR Implements/Amends.** None; conformance evidence for approved decisions.

**Falsification.** One independent scratch mutation only: bypass the Tier 3 fail-closed path. It must be detected; restore and re-verify.

**Gate 7 — Integrated evidence accepted.** All applicable criteria pass; the independent mutation is detected and restored; no unapproved provider/data/model change or unexplained file remains.

### Stage 8 — ADR Consolidation & Phase Sign-Off

**Goal.** Close the loop between decided, built, verified, and recorded before Phase 6 may start.

**Actions**

1. Reconcile every implementation change against the approved Phase 5 decisions, accepted feature specs, invariants, and execution gates.
2. Create or amend no ADR by default. Record new ADRs only for newly approved decisions that meet the project ADR criteria; never edit prior accepted ADRs.
3. Complete the Phase 5 implementation plan's PIR with actual results, deviations, findings, owners, and remediation status.
4. Update the implemented-state/status record, roadmap, and any affected evaluation/runbook artifacts. Reconcile R-15, A-04, DVC status, and CI branch-protection claims against evidence.
5. Record the exact Tier 1 and Tier 3 gate outcomes, selected threshold decision, provider-backed evaluation result/limitations, grounding qualification disposition, CI run, skips, and independent falsification.
6. Confirm the roadmap exit criteria and Phase 6 entry conditions. Obtain explicit owner sign-off.

**Inputs / dependencies.** Gate 7; all stage records; Phase 5 PIR.

**ADR Implements/Amends.** Consolidates only accepted ADRs; any new ADR requires the separate approval process.

**Falsification.** Documentation-to-reality audit: every closure claim must point to code/configuration, a test or CI result, or an approved decision. Unsupported claims fail the gate.

**Gate 8 — Phase 5 closed; Phase 6 may start.** All earlier gates passed; material findings are resolved or owner-accepted; ADR/status/PIR records agree; exit evidence is complete; owner sign-off is recorded. No subsequent phase starts before this gate.

---

## 6. Global Execution Controls & Change Handling

1. **Sequential stages.** No later stage starts before its predecessor passes.
2. **Stop-the-line.** Unexpected failures, regressions, malformed evidence, or suite mutations stop the affected stage. Preserve evidence; diagnose and verify before resuming.
3. **Approved scope only.** No Tier 1 retraining, model/threshold change, Tier 2 behavior change, schema migration, provider/model swap, DVC remote provisioning, full `dvc repro`, or artifact promotion without separate approval.
4. **Evidence-gated values.** The ≥90% detection value is a candidate only. No final threshold or false-escalation pass bar is invented. Report evidence and return to the owner.
5. **Provider boundary.** Routine PR CI makes no provider calls. Candidate qualification and grounding calls require an approved call/token/cost/time budget and separate run authorization; all calls use the existing gateway.
6. **DVC boundary.** Keep PR controls offline. Full DVC placement remains evidence-gated; do not infer data availability from the current workspace copy.
7. **Merge boundary.** A failing job is not described as merge-blocking until the repository's required-check policy is verified. Do not alter branch protection in this phase without separate authorization.
8. **Secret and data hygiene.** Use only synthetic/public data; do not commit or log secrets, prompts with sensitive content, or borrower data.
9. **Change handling.** For any material scope, metric, data, provider, interface, or promotion-boundary change, stop and record: original decision, new evidence, proposed change, downstream impact, recommendation, and owner decision. Update the implementation plan and affected SDDs before resuming.
10. **Recovery.** Keep synthetic controls and evaluation outputs in disposable/temp locations until reviewed. No generated candidate is promoted or replaces the frozen serving artifact. On a failed stage, revert only that stage's authorized changes; preserve unrelated user work.

---

## 7. Acceptance Evidence Checklist

- [x] Approved decision and SDD package; execution plan approval recorded.
- [x] Tier 1 and Tier 3 evidence are separately versioned with distinct labels/provenance.
- [x] Tier 1 export-path pass/fail controls execute in clean CI; failed candidate creates no artifact.
- [x] Tier 3 offline evaluator uses production deterministic scoring and reports detection plus false escalation.
- [x] Final Tier 3 operating point/bar is owner-reviewed; ≥90% remains only a candidate unless approved after evidence.
- [x] Provider-backed candidate result is versioned, bounded, gateway-routed, and explicitly authorized.
- [x] Grounding qualification is bounded and documented; no mandatory gate is introduced without a later decision.
- [x] CI runs offline controls and returns nonzero on expected failure; merge-blocking status matches repository settings.
- [x] Great Expectations negative control remains effective; tracked suite is not mutated by tests.
- [x] Full suite, Ruff, Pyright, module-size, and relevant container/CI checks have recorded outcomes and skips.
- [x] One independent Tier 3 fail-closed mutation is detected, restored, and reverified green.
- [x] No unapproved retrain, promotion, provider call, DVC run, secret, or unrelated file change.
- [ ] PIR, ADRs, status, roadmap, limitations, and Phase 6 entry conditions agree with observed evidence.

---

## 8. Summary Table & Stage Record

Detailed stage records, command output, falsification evidence, and gate results are maintained in [`stages_evidence.md`](stages_evidence.md). Keep this execution plan to phase-level sequencing and current gate status.

| Stage | Name | Primary deliverable | ADRs | Gate | Status |
| --- | --- | --- | --- | --- | --- |
| 0 | Pre-Implementation Verification & Dependency Check | Baseline and approved readiness record | None new | Passed; DVC/required-check limitations recorded | Passed — 2026-12-03 |
| 1 | Evaluation Evidence & Contract Baseline | Separate versioned evaluation assets | None new | Evidence labels/provenance validate | Passed — 2026-12-04 |
| 2 | Tier 1 Promotion-Path Gate | Dataset-independent dual-gate export control | None new | Fail-before-export and pass controls run in CI | Passed — 2026-12-04 |
| 3 | Tier 3 Offline Evaluation & Threshold Evidence | Scorecard and owner-reviewed operating point | None new | Criteria disposition recorded | Passed — 2026-12-05 |
| 4 | Tier 3 Candidate Qualification | Versioned, bounded provider-backed evaluation | None new | Candidate not ready on negative control | Closed — 2026-12-08 (Gate 4 not passed) |
| 5 | Grounding Qualification | Bounded comparison and recommendation | None new | Results recorded; no gate added | Passed — 2026-12-09 |
| 6 | CI Integration & Regression Verification | Required offline gate checks | None new | Failure is observable in CI | Passed — 2026-12-09 |
| 7 | Integrated Acceptance & One-Time Independent Falsification | Full evidence and mutation record | None new | Mutation detected; all checks green after restore | Passed — 2026-12-09 |
| 8 | ADR Consolidation & Phase Sign-Off | PIR, as-built records, owner sign-off | Only if newly approved | Phase 5 closed | Not started |
