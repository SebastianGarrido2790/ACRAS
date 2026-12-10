# Phase 5 — Evaluation Harness & Governance Gates

**Status:** All decision batches approved; all candidate features accepted. SDD drafting, qualification results, and implementation authorization remain pending.
**Planning baseline:** 2026-12-02
**Phase status:** Planning; no Phase 5 implementation authorized by this document.

## Purpose

This living document translates the Phase 5 roadmap scope into the minimum decisions needed before implementation. It connects the approved project intent to the observed system, records the trade-offs, and identifies which choices require owner approval.

It is intentionally not a feature specification, execution plan, or claim that an evaluation gate is already enforced. Candidate features remain hypotheses until approved. Where current artifacts conflict, the conflict is recorded for resolution rather than silently reconciled.

## 1. Phase Context

| Item | Phase 5 record |
| --- | --- |
| Objective | Make the existing Tier 1 calibration/discrimination and Tier 3 divergence rules repeatable, evidence-backed, and enforceable at the agreed promotion boundary. |
| Roadmap exit criteria | CI demonstrably blocks (1) a deliberately miscalibrated Tier 1 candidate and (2) a deliberately non-divergent Tier 3 configuration. |
| Requirements | PRD FR12 (Tier 1 calibration **and** discrimination before serving promotion); FR13 (Tier 3 divergence gate against engineered golden cases); relevant quality, reproducibility, and auditability requirements. |
| Invariants | INV-1, INV-2, INV-3, INV-4, INV-5, INV-6, INV-7, INV-9, INV-10. INV-8 also constrains any Tier 3 evaluation inputs to the CRO / Growth / Capital roles. |
| Existing ADRs | ADR-003, ADR-004, ADR-005, ADR-007, ADR-010, ADR-011, ADR-013, ADR-015, ADR-018, ADR-020, ADR-022, ADR-027, ADR-034. |
| Upstream dependencies | Phase 1 promotion function and pinned model/data; Phase 4 divergence, confidence, escalation, configuration, and SC-01…SC-05 fixtures. |
| Downstream dependencies | Phase 6 consumes the Phase 4 trace contract and depends on the governance gates being available; Phase 7 validates the integrated system. |
| Constraints | No real customer data; synthetic/public data only. Avoid routine provider calls, retraining, network dependence, new evaluation infrastructure, and unsupported population-performance claims. Preserve the approved deterministic/probabilistic boundary. |
| Entry conditions | Use the approved decisions in §5; reconcile current DVC/CI and readiness records in §2; resolve evidence-dependent thresholds and qualification budgets in the relevant SDD before implementation. |
| Exit evidence | Both roadmap negative controls fail closed through the approved CI boundary; accepted quality bars and thresholds are recorded; tests and CI behavior are reproducible; material limitations and the post-implementation review are complete. A red/green test alone does not establish population calibration or persona quality. |

**Scope interpretation:** Phase 5 evaluates and enforces gates; it does not inherently authorize Tier 1 retraining, model replacement, new serving behavior, Tier 2 changes, or promotion of a new artifact. Those remain separate decisions.

## 2. Current State Audit

Read-only repository inspection for this draft. No tests, training, DVC reproduction, provider calls, or CI runs were performed.

### Implemented state

| Area | Observed state | Phase 5 implication |
| --- | --- | --- |
| Tier 1 gate | `src/pipelines/training/promotion_gate.py` implements Brier-score calibration and ROC-AUC discrimination checks. `src/pipelines/training/promote.py` calls both and refuses export on failure. `params.yaml` currently sets Brier `<= 0.030` and AUC `>= 0.850`. | Gate logic and export boundary exist; Phase 5 must establish CI evidence for the real promotion boundary, not duplicate the metric functions. |
| Tier 1 tests | `tests/unit/test_promotion_gate.py` has synthetic pass and fail controls, including high-AUC/miscalibrated input. `tests/unit/test_model_promotion.py` tests blocking at `promote_and_export_model`, but its fixture skips when processed parquet is absent. | The pure gate negative control is data-independent. The promotion-path negative control is not guaranteed to execute in a clean CI checkout. |
| Tier 1 evidence | The calibration disclosure records CV Brier `0.022884` as the conservative estimate and held-out test Brier `0.020766` as selection-optimistic; it says no independent final evaluation was performed. The model remains the Phase 1 frozen XGBoost/isotonic artifact. | Do not present a CI control test as a fresh model-quality evaluation. Do not retrain or change the gate thresholds without a separate decision. |
| Tier 3 gate inputs | `src/agents/orchestration/divergence.py` and `escalation.py` implement deterministic scoring and HITL behavior. `params.yaml` marks divergence `0.50` and Tier 1 confidence `0.30` provisional; `rating_boundary_margin` is the selected confidence proxy. | The mechanism exists; values are not yet evidence-calibrated or population-validated. |
| Tier 3 fixtures | `tests/fixtures/sc_01…sc_05_bundle.json` contain synthetic evidence and recorded persona verdicts. `tests/unit/test_offline_harness.py` replays them through production convergence/report code and covers success, escalation, and incomplete. | These verify scoring and failure contracts, not fresh persona-generation quality. The planned 20–40-case Phase 5 corpus and its labels are not present. |
| Tier 3 promotion | No separate Tier 3 promotion registry or promotion function was found in `src/`. | The owner must define what “Tier 3 promotion” means operationally for this phase; do not imply an existing serving-promotion control. |
| CI | `.github/workflows/ci.yml` runs quality/module-size checks, the pytest suite, and a Docker build. It does not run DVC or a distinct golden-set evaluation job. It does not retrieve the DVC dataset. Repository branch-protection requirements were not inspected. | A failed workflow job is not proof that merging is blocked unless the relevant status check is required by repository policy. |
| Great Expectations | `build_bankruptcy_suite()` now defaults to an ephemeral context with `save=False`; tests assert the tracked suite hash is unchanged. | The source appears to contain the R-15 non-mutating fix, but the remediation and Phase 4 closure records still list R-15 as open. Confirm with the planned validation run and reconcile records. |
| DVC | The current `dvc.yaml` contains `validate → train → evaluate_gate`; `.dvc/config` points to a local sibling remote that is absent here. No `dvc.lock` was found. The raw CSV is present in this workspace but is not Git-tracked as a normal file; the DVC pointer is tracked. | The graph has not been evidenced as reproducible in a clean clone. Running it performs training/promotion work and depends on data access; it is not a harmless CI check. |

### Material record conflicts to resolve

| Conflict | Evidence | Required handling |
| --- | --- | --- |
| DVC topology | Live `dvc.yaml` contains the three-stage graph, while its header and older Wave A records describe a draft and a live `validate → stub_train` graph. The remote remains absent. | Reconcile the as-built record and determine whether Phase 5 CI should execute the graph. Do not infer reproducibility from the YAML alone. |
| R-15 status | Current source/tests implement an ephemeral, non-mutating suite build; remediation and Phase 4 residual records still say the GX mutation is open. | Verify the non-mutation behavior in the approved test run, then update the status record through the normal documentation closeout. |
| A-04 model disposition | The remediation approval and this Phase 5 Batch 1 approval retain/no-retrain for the frozen model; the calibration disclosure and Phase 4 residuals still say the freeze/retrain decision is pending/open. | Reconcile the stale status wording. Retaining the model does not mean an independent final model evaluation is complete. |
| Calibration bound | Current config and Phase 1 decision records use Brier `0.030` and AUC `0.850`; the scoping document still calls the numeric calibration bound unfixed. | Preserve the implemented/accepted thresholds unless the owner explicitly supersedes them; correct the stale requirement wording during phase closeout. |
| Grounding scope | The PRD/scoping/runbook and blueprint mention a grounding metric/check; the Phase 4 feature spec deferred qualitative LLM-judge grounding and implemented deterministic numeric grounding only. | Decide whether qualitative grounding is a Phase 5 release gate, a qualification experiment, or deferred. Do not bundle it into divergence scoring. |

## 3. Phase Scope and Requirement Assessment

### Accepted Phase 5 scope

- Versioned, labeled evaluation evidence sufficient to exercise the Tier 1 and Tier 3 gates.
- A hermetic CI path that proves a Tier 1 candidate failing either required metric is not exported/promoted.
- A Tier 3 evaluation path that measures both engineered divergence detection and false escalation on expected-converge cases, and fails closed on a deliberately non-divergent control.
- Regression checks and CI wiring at the promotion boundary approved by the owner.
- Evidence that a failed Great Expectations check still prevents training if the DVC training path is run.
- A documented decision on whether qualitative grounding is evaluated or deferred.

### Out of scope unless separately approved

- Tier 1 retraining, model selection, feature-policy changes, threshold changes, or a fresh production model promotion.
- Tier 2 calculation or configuration changes; EvidenceBundle schema changes; provider, gateway, or persona-model swaps.
- Durable traces, dashboard work, production monitoring/drift detection, customer data, or statistical claims about real lender populations.
- Adding a new Tier 3 registry or release service merely to make the phrase “promotion gate” concrete.
- Making every PR depend on live provider access or DVC remote availability without an approved cost, secret, and reliability boundary.

### Requirement qualifications

1. PRD FR12 is already implemented at the function and export layers. The Phase 5 gap is reliable CI evidence at the actual promotion boundary and a declared evaluation-data policy.
2. PRD FR13 and the roadmap require a Tier 3 divergence gate, but recorded verdict replay does not prove that changed prompts/model settings will generate divergent verdicts. The hybrid evaluation boundary is approved; the SDD must specify its inputs and enforcement details.
3. A hand-authored 20–40-case persona set can test engineered converge/diverge behavior. It cannot estimate a Tier 1 Brier score: that requires labeled outcomes and candidate PDs. These are distinct evaluation assets and must not be conflated.
4. Scoping proposes at least 90% detection on engineered-divergence cases. The owner approved it as a candidate bar for evaluation, not as a final pass threshold. A recall-only target is unsafe as a sole gate because “always escalate” could pass; report false escalation on expected-converge cases as well.
5. Phase 4 evidence explicitly says five synthetic fixtures prove mechanism behavior only, not calibration, grounding, or population performance. Phase 5 must preserve that distinction.

## 4. Candidate Feature Register

**Owner decision, 2026-12-02:** All four candidate features are accepted into Phase 5 scope. Acceptance authorizes progressing to concise SDD specifications; it does not authorize implementation, provider calls, training, or artifact promotion. Keep closely related work together rather than creating one spec per check.

| Candidate ID / proposed SDD folder | Candidate feature | Requirement / need | Current-state gap | Dependencies | Acceptance evidence | Disposition / SDD depth |
| --- | --- | --- | --- | --- | --- | --- |
| `P5-01` / `001-evaluation-evidence` | Separate, versioned evaluation assets and a small shared harness contract | PRD FR12/13; roadmap golden dataset; INV-3/4 | Tier 1 uses labeled arrays; Tier 3 has five synthetic bundles with recorded verdicts; no Phase 5 corpus or common evaluation record exists. | D5-01; D5-03; D5-04 | Data provenance, labels, expected outcome, model/config version, and evaluator result are recoverable; Tier 1 labels are not replaced by persona labels. | **Accepted for Phase 5 SDD.** One concise integrated spec section; no separate asset feature per tier unless an interface requires it. |
| `P5-02` / `002-tier1-promotion-ci-gate` | Prove the dual gate blocks the actual artifact-export path in CI | PRD FR12; INV-3; ADR-003/027 | Pure gate negative tests run in pytest; the export-path test may skip without local processed data; no dedicated evaluation job. | D5-02; D5-03; approved CI/DVC boundary | Deliberately miscalibrated high-AUC candidate cannot write/export an artifact; valid control passes; checks run in clean CI without silently skipping. | **Accepted for Phase 5 SDD.** Respect the approved no-retrain posture and DVC/CI boundary. |
| `P5-03` / `003-tier3-divergence-gate` | Evaluate calibrated divergence/escalation behavior and enforce the approved promotion check | PRD FR8/13; roadmap exit; INV-4/5/9/10; ADR-004/005 | Production convergence exists, but thresholds remain provisional; current replay does not regenerate persona outputs; no Tier 3 promotion mechanism or golden-set gate exists. | D5-01; D5-04; D5-05 | Expected-diverge controls meet the approved detection bar; expected-converge cases report false escalation; a deliberately non-divergent control is blocked; HITL/no-auto-approval behavior remains intact. | **Accepted for Phase 5 SDD.** One cohesive spec may cover dataset, evaluator, and gate if the approved boundary is a single workflow. |
| `P5-04` / `004-grounding-qualification` | Qualify whether qualitative grounding warrants a release gate | PRD/scoping success metric; blueprint validator sandwich; runbook §6 | Current reports structurally ground numeric fields; no accepted qualitative grounding method or baseline exists. | D5-06; gateway and cost boundary if an LLM judge is evaluated | Small annotated adversarial set compares candidate checks for missed/false claims, repeatability, and cost; result and recommendation recorded before any gate is added. | **Accepted as qualification only.** No qualitative grounding release gate is approved; keep qualification out of the divergence evaluator. |

## 5. Decision Log Summary

**Batches 1–3 were approved by the owner on 2026-12-02.** Approval of the Batch 2 evaluation method does not pre-approve a final numeric threshold. Batch 3 approves a grounding qualification, not a mandatory grounding gate.

| ID | Decision | Approval required | Status |
| --- | --- | --- | --- |
| **D5-01** | **Keep model-calibration evidence and Tier 3 persona-golden evidence as separate versioned assets.** | No — one viable option under the metric semantics. | ✅ **Approved / acknowledged — 2026-12-02 (Batch 1)** |
| **D5-02** | **Preserve the current Tier 1 thresholds and frozen model; no retraining or threshold change.** | No to preserving; yes to any change or retraining. | ✅ **Approved — 2026-12-02 (Batch 1)**; reconcile stale A-04 status wording |
| **D5-03** | **Use the hybrid CI/DVC boundary: offline PR gate tests; DVC readiness qualification before deciding full-DVC CI placement.** | Yes | ✅ **Approved — 2026-12-02 (Batch 1)**; full-DVC placement remains evidence-gated |
| **D5-04** | **Use labeled cases to select/report the divergence operating point; keep the confidence threshold provisional.** | Yes for divergence target/final threshold; no to retaining `.30` as provisional. | ✅ **Approved method — 2026-12-02 (Batch 2); final numeric criteria remain evidence-dependent** |
| **D5-05** | **Use offline CI controls plus versioned provider-backed candidate evaluation before promotion-ready status.** | Yes | ✅ **Approved hybrid boundary — 2026-12-02 (Batch 2); 20-case / $1 evaluation budget approved 2026-12-02; merge-blocking policy must be verified** |
| **D5-06** | **Run a bounded qualitative-grounding qualification before deciding whether to add a release gate.** | Qualification and 10-case/$0.50 stop-threshold budget approved; separate run authorization remains required. | ✅ **Qualification approved 2026-12-02 (Batch 3); budget approved 2026-12-03; gate decision remains evidence-dependent** |

### Recommended approval batches

| Batch | Decisions | Why this order |
| --- | --- | --- |
| **1 — readiness and data** | **D5-01, D5-02, D5-03 — ✅ Approved / acknowledged 2026-12-02** | Establish what evidence is valid and whether a data-backed DVC job is feasible before designing gate execution. |
| **2 — Tier 3 gate contract** | **D5-04, D5-05 — ✅ Approved 2026-12-02** | Agree on the success bar, threshold policy, evaluation inputs, and the boundary CI actually blocks. |
| **3 — optional quality scope** | **D5-06 — ✅ Qualification approved 2026-12-02** | Add qualitative grounding only if a small qualification shows sufficient value for its cost and reliability. |

## 6. Decisions

### D5-01 — Keep evaluation evidence types separate

**Question.** Can one small golden dataset serve both Tier 1 calibration and Tier 3 persona-divergence evaluation?

**Context.** Tier 1 calibration compares predicted PD with observed binary outcomes. Tier 3 evaluation labels whether structured persona verdicts should converge or diverge. The five existing Phase 4 fixtures are synthetic bundles with recorded verdicts, not a sample of observed default outcomes.

**Governing requirements.** PRD FR12/13; INV-3/4; ADR-003/004/011/027.

**Options.**

- **A. One shared golden dataset and one score.** Fewer files, but the case labels do not have the same meaning; synthetic persona expectations cannot estimate calibration.
- **B. Separate versioned evaluation assets with a common report format.** A labeled Tier 1 evaluation source remains distinct from Tier 3 cases labeled for expected convergence/divergence; evaluator output can share run metadata without conflating metrics.

**Trade-offs.** A is superficially simpler but would make calibration results invalid or misleading. B adds a small amount of asset organization while preserving the meaning and provenance of each metric.

**Recommendation.** **B. Treat model calibration and persona divergence as different evaluation problems.** Keep the current public dataset's entity-type caveat visible; do not claim population representativeness from the Tier 3 fixtures.

**Approval.** No approval required — only one viable option exists under the metric semantics. Owner acknowledged 2026-12-02 (Batch 1).

**Decision status.** ✅ **Approved / acknowledged — 2026-12-02 (Batch 1).**

**Consequences.** SDDs must identify separate labels, provenance, and limitations for each asset. A numerical Brier result must never be computed from the persona golden set.

### D5-02 — Preserve the accepted Tier 1 gate until new evidence and approval

**Question.** Should Phase 5 change the Tier 1 metric thresholds or retrain the frozen model while wiring the gate?

**Context.** The current configuration uses Brier `<= 0.030` and ROC-AUC `>= 0.850`; Phase 1 records these as release thresholds and INV-3 requires both calibration and discrimination. The frozen model's CV Brier is disclosed as `0.022884`; the lower test Brier is selection-optimistic. The evidence does not establish an independent final population estimate.

**Governing requirements.** INV-1/3/7; PRD FR12; ADR-003/010/018/020/022/027; current `params.yaml` and the Tier 1 calibration disclosure.

**Options.**

- **A. Retain the existing `.030` / `.850` thresholds and frozen model; test gate behavior without claiming a new model-quality result.**
- **B. Change thresholds or retrain/reselect during Phase 5.** This changes model behavior and would require independent data/evaluation evidence and owner authorization.

**Trade-offs.** A is narrow, preserves the accepted model/promotion contract, and supports an offline negative control. B may improve the model or criterion but expands scope, risks reusing selection-contaminated evidence, and is not required to prove the gate works.

**Recommendation.** **A. Preserve the current thresholds and no-retrain posture.** The calibration bar in the scoping document should be reconciled with the existing accepted configuration; do not silently interpret its stale “not yet fixed” note as permission to change values.

**Approval.** No approval required to preserve the current accepted values. Owner approval is required before any retraining, threshold change, or new model promotion. Owner approval recorded 2026-12-02 (Batch 1).

**Decision status.** ✅ **Approved — 2026-12-02 (Batch 1).** A-04 retain/no-retrain is confirmed for Phase 5; the independent final evaluation remains incomplete, and stale record wording must be reconciled.

**Consequences.** The Phase 5 Tier 1 negative control should exercise the actual export guard without requiring a fresh model fit. Report the current model's selection-leakage limitation accurately.

### D5-03 — Select the DVC/CI training boundary

**Question.** Should each PR run the full `validate → train → evaluate_gate` DVC graph, or should CI remain hermetic and test promotion with controlled inputs?

**Context.** The accepted CI plan deferred full DVC reproduction to Phase 5. The current workflow does not run DVC. The live `dvc.yaml` has a three-stage graph, but there is no `dvc.lock` and the configured local remote is absent. An older Phase 4 readiness record lists A-04/R-14 as open; Batch 1 now confirms retain/no-retrain for A-04, while R-14 remains open. A full reproduction trains and promotes; it is not a read-only gate test.

**Governing requirements.** PRD FR11/12; INV-3/7; ADR-007/010/015/027; A-04 and R-14/R-15 records.

**Options.**

- **A. Full DVC reproduction on every PR.** Strongest end-to-end lineage evidence, but depends on clean-clone data access and executes training/promotion on each run.
- **B. Offline CI gate tests only.** Fast and deterministic; does not verify the full DVC lineage or clean-clone retrieval.
- **C. Hybrid.** Offline, dataset-independent promotion controls on every PR; a separately authorized data-backed DVC qualification/reproduction after resolving the remote and model disposition. Decide from measured runtime and reproducibility whether that data-backed job is per-PR, scheduled, or manual.

**Trade-offs.** A best matches the old deferral language but is currently blocked by missing remote evidence and conflicts with the unresolved model-disposition record. B is feasible now but does not close the DVC reproducibility gap. C preserves fast PR feedback without claiming end-to-end DVC proof; it requires a later explicit decision about the data-backed job.

**Recommendation.** **C, with the full-DVC placement unresolved until readiness evidence exists.** First reconcile the live graph and stale records, verify clean-clone data access and R-15 non-mutation, then propose a bounded DVC run. Do not run training or promotion as part of this planning work. If full `dvc repro` remains out of CI, record the approved disposition rather than silently dropping the earlier deferral.

**Approval.** The owner approved the hybrid boundary and readiness-qualification approach on 2026-12-02 (Batch 1). This does not authorize remote provisioning, a DVC reproduction that trains/promotes, or any artifact promotion; those require separate authorization.

**Decision status.** ✅ **Approved — 2026-12-02 (Batch 1), with full-DVC CI placement still evidence-gated.**

**Consequences.** Candidate SDDs must not depend on data that a clean CI runner cannot retrieve. Keep an offline negative control even if a DVC job is later added. Reconcile the DVC graph/header and A-04/R-14/R-15 status before claiming CI reproducibility.

### D5-04 — Approve Tier 3 operating criteria; keep unsupported values provisional

**Question.** How should Phase 5 select and report Tier 3 operating thresholds without turning five synthetic fixtures into a statistical claim?

**Context.** Phase 4 approved the deterministic divergence function and selected `rating_boundary_margin`, but `.50` divergence and `.30` Tier 1 confidence remain provisional. The scoping document proposes at least 90% detection on engineered-divergence cases and explicitly requires owner sign-off. No numeric false-escalation bar is recorded.

**Governing requirements.** PRD FR8/13 and Scenario 2; INV-4/5/9/10; ADR-004/005; Phase 4 provisional configuration and seed evidence.

#### D5-04a — Divergence threshold and detection target

**Options.**

- **A. Freeze `.50` and call it calibrated.** Simple, but unsupported by the current evidence.
- **B. Score a versioned, owner-labeled set of expected-converge and engineered-diverge cases; choose a provisional operating point using both divergence detection and false-escalation results. Preserve the current deterministic formula and `>=` boundary.**
- **C. Leave the numeric threshold unresolved until a short qualification confirms that the available labels and cases produce a meaningful operating point.**

**Recommendation.** **B for the selection method; C for the final number until the cases are scored.** Use the proposed `>= 90%` engineered-divergence detection target as a candidate bar, not an approved threshold. Report false escalation on expected-converge cases alongside it. If the set cannot support an acceptable operating point, return to the owner; do not lower the bar or force escalation silently.

**Approval.** Owner approved the evidence-based selection/reporting method on 2026-12-02 (Batch 2). The `>= 90%` figure remains a candidate for evaluation, not a final pass threshold; any final detection target or false-escalation limit requires review of the scored evidence.

**Decision status.** ✅ **Approved method — 2026-12-02 (Batch 2).** Candidate metric targets and the numeric operating point remain unresolved pending evaluation evidence and owner review.

#### D5-04b — Tier 1 confidence threshold

**Decision.** Retain `rating_boundary_margin` and `.30` as provisional Phase 4 behavior until evidence supports a change. The proxy measures proximity to a rating boundary; it is not a statistically calibrated probability of correctness.

**Approval.** No approval required to retain the approved provisional configuration. Owner approval is required to declare it final or change the value/proxy.

**Consequences.** The Tier 3 gate evaluates divergence and Tier 1 confidence as distinct reasons. No threshold is presented as population-calibrated solely because it separates SC-01 from SC-05.

### D5-05 — Define what CI evaluates and what it blocks for Tier 3

**Question.** Can the Phase 5 CI gate evaluate changed persona behavior without live providers, and what constitutes a blocked Tier 3 promotion?

**Context.** The offline harness replays recorded verdicts through production scoring but does not regenerate them from current prompts. There is no Tier 3 promotion service in the source. Per-PR live calls add provider cost, rate-limit exposure, secrets, latency, and nondeterministic results; temperature zero does not guarantee provider determinism.

**Governing requirements.** PRD FR13 and roadmap exit criteria; INV-4/5/6/9/10; ADR-004/005/006/034; CI workflow and Phase 4 offline harness.

**Options.**

- **A. Live provider evaluation on every PR.** Directly checks current prompts, but introduces secrets/network/cost and can make CI flaky.
- **B. Offline recorded-response evaluation only.** Deterministic and cheap; checks evaluator/gate behavior but cannot establish that changed prompts generate diverse responses.
- **C. Hybrid boundary.** Require offline golden-set replay and deliberately non-divergent negative controls in normal CI. Separately evaluate a changed candidate prompt/model using an explicitly authorized provider-backed qualification before declaring it promotable; save the result with case-set and model/prompt versions. Do not create a new registry unless the owner approves it.

**Trade-offs.** A offers direct behavioral evidence at ongoing cost and reliability risk. B is strong evidence for deterministic gate correctness but weak evidence for fresh generation. C separates deterministic enforcement from stochastic qualification, but requires agreement on how that qualification blocks promotion. A CI failure only blocks a merge if the repository requires that status check; that policy is not established by the workflow file.

**Recommendation.** **C, subject to owner approval of the promotion boundary.** Keep regular PR checks offline. For the roadmap exit demonstration, include a negative control that simulates a deliberately non-divergent candidate and proves the evaluator rejects it. Do not claim that this control proves live prompt quality. Require a versioned candidate evaluation before any Tier 3 configuration is called promotion-ready.

**Approval.** Owner approved the hybrid boundary on 2026-12-02 (Batch 2): offline CI controls plus versioned provider-backed evaluation before promotion-ready status. The owner approved the initial 20-case qualification budget on 2026-12-02: existing per-case caps of 6 gateway calls, 60 seconds, and $0.05; $1.00 aggregate stop threshold. Since the per-case cost check is post-run, the aggregate threshold is not an in-flight hard ceiling; any overrun or unknown cost is recorded and blocks promotion-ready status. Repository branch-protection settings were not changed; verify the required-check policy before claiming that a failing job blocks merges.

**Decision status.** ✅ **Approved hybrid boundary and provider-evaluation budget — 2026-12-02.** Merge-blocking policy remains to be verified.

**Consequences.** The SDD must define the candidate identity, expected labels, evaluator failure contract, artifact/version record, and the exact CI/release action blocked. Any LLM evaluation call must use the existing gateway; divergence itself remains deterministic and is never scored by an LLM judge.

### D5-06 — Qualitative grounding: qualify before adding a release gate

**Question.** Should qualitative claims in persona rationale be checked by an LLM judge as a Phase 5 release gate?

**Context.** The PRD/scoping metric and runbook propose grounding evaluation. Current code structurally grounds report numbers and has no qualitative grounding evaluator. Phase 4 deliberately deferred qualitative judge behavior. An LLM judge is not prohibited for grounding, but it must not participate in divergence scoring and would add another model call and its own error modes.

**Governing requirements.** PRD FR13 and auditability/success metrics; INV-1/2/4/6; ADR-002/004/006; Phase 4 approved feature boundary.

**Options.**

- **A. Add an LLM-as-judge as a mandatory CI/promotion gate immediately.** Matches the runbook proposal but assumes an unqualified evaluator and adds cost, secrets, latency, and false-positive/negative risk.
- **B. Defer qualitative grounding; retain deterministic numeric traceability checks.** Lowest complexity, but leaves the qualitative success metric unmeasured.
- **C. Unresolved pending a bounded qualification:** annotate a small synthetic set of supported/unsupported claims, compare a deterministic claim check with a gateway-routed judge, record misses, false flags, repeatability, and cost, then return for an owner decision.

**Recommendation.** **C.** Do not add an unqualified judge to CI. Approve the qualification only if its scope and provider-call budget are accepted; otherwise choose B and record the metric as deferred rather than imply it is covered.

**Approval.** Owner approved option C on 2026-12-02 (Batch 3) and approved its initial run budget on 2026-12-03: 10 synthetic claim cases, one Gateway completion per case (maximum 10 Gateway calls, up to 20 provider attempts through fallback), no repair calls, and a `$0.50` aggregate stop threshold. Judge repeatability is not measured in this run. This does not approve a mandatory grounding gate or authorize implementation/provider calls; separate run authorization remains required. No approval is needed to preserve deterministic numeric checks and defer qualitative judging if the qualification does not justify a gate.

**Decision status.** ✅ **Qualification approved — 2026-12-02 (Batch 3); run budget approved — 2026-12-03.** Whether to adopt a qualitative grounding release gate remains unresolved pending results and a separate owner decision.

**Consequences.** The qualification must use synthetic data, route any model call through the existing gateway, keep the judge isolated from divergence/escalation, and report limitations. A grounding pass rate is not a population guarantee.

## 7. What Happens After Approval

1. Record the owner's choices and date in the relevant decision sections. Keep rejected options and the evidence that ruled them out.
2. Reconcile the DVC, R-15, A-04, and calibration-bound records identified in §2. If their authoritative status remains disputed, stop the affected implementation scope.
3. Decide whether any approved choice meets the project's ADR threshold; create no speculative ADR and assign no ADR number before approval.
4. Draft concise `spec.md` files for the accepted candidates in §4. Each spec must define data/label provenance, the CI failure contract, approved thresholds or unresolved evidence gates, and observable evidence. SDD approval is still required before implementation.
5. Create the phase execution plan and task breakdown from the approved specs and decisions. Include stage gates, validation, the DVC/CI boundary, and recovery for generated artifacts.
6. Obtain separate implementation authorization. Approval of this plan or a decision does not authorize training, artifact promotion, provider calls, or unrelated code changes.
7. Validate the approved exit criteria in CI, inspect the resulting diff and working-tree effects, and complete §8 before phase sign-off. Any material change to scope, data, thresholds, provider use, or promotion semantics returns for approval.

## 8. Post-Implementation Review & Remediation

Complete with actual evidence after implementation. Do not mark a row complete based only on a passing unit test or a planned CI configuration.

| Item | Expectation | Actual | Finding | Severity | Remediation | Status |
| --- | --- | --- | --- | --- | --- | --- |
| Tier 1 calibration gate | Approved Brier threshold enforced with discrimination; failing candidate is blocked before artifact export. | Stage 2 T1G-T01…T04: passing control writes only a `tmp_path` bundle; high-AUC/miscalibrated (Brier ~0.608, AUC 1.0) and calibrated/chance-AUC (Brier ~0.0291, AUC 0.5) candidates raise `PromotionGateError` and write no artifact; invalid inputs fail closed. | Gate behavior verified on synthetic controls; no new independent population-calibration estimate. | Low | None; retain A-04 disclosure. | Verified |
| Tier 1 CI execution | Negative control executes in clean CI without silently skipping; DVC status and limitations accurately recorded. | Stage 6 explicit gate-control step: 101 passed / 0 skipped; remote CI `47430533805` (Stage 2) and `48388793294` (Stage 6) succeeded. DVC remote absent, no `dvc.lock`, no full `dvc repro` authorized. | Controls are compiled into CI; clean-clone DVC reproduction remains unverified. | Low | Recorded limitation; no DVC run authorized. | Verified with limitation |
| Great Expectations / training boundary | Failed data contract prevents training; suite tests do not mutate tracked expectations. | `test_build_bankruptcy_suite_does_not_mutate_tracked_suite` passes; the 2026-12-09 Stage 7 full-suite run produced no changes to the tracked GX suite; R-15 current evidence reconciled 2026-12-09. | R-15 is resolved by current code/tests; historical remediation record preserved. | Low | None; regression would stop the line. | Verified |
| Tier 3 divergence gate | Approved case labels and threshold; divergence detection and false escalation reported; non-divergent control is rejected. | `tier3-golden-v3` at owner-approved `0.50`: 7/7 detection, 0/13 false escalation; collapsed candidate blocked by `no_expected_diverge_detected` + `detection_below_approved_bar`; Stage 7 mutation detected. | Authored-set evidence only; no population claim. | Low | None. | Verified |
| Tier 3 promotion boundary | CI/release control blocks exactly the approved action; no unsupported claim of live prompt validation. | Live `tier3-prompts-v2` on v3: 5/7 detection, 0/13 false escalation (paced), fallback on 14/20, `$0.027095`; not promotion-ready. Gate 4 closed not passed; no clean primary-only run achievable on free-tier credentials. | Candidate-specific result; fallback and detection bars block promotion. | Medium | Owner-accepted Stage 4 closure 2026-12-08; reopen requires new credential/provider basis. | Owner-accepted; not passed |
| Qualitative grounding | If approved, qualification/gate evidence and cost are recorded; otherwise explicit deferral remains. | Stage 5: 10/10 cases, judge 0 missed/false support and 0 uncertain; deterministic 0/0 on 8 assessable + 2 unassessable; `$0.001708`; repeatability not measured; no gate added; recommendation defer. | Bounded synthetic qualification only; judge repeatability unmeasured. | Low | Defer mandatory gate; revisit with larger independently labelled set and repeatability budget. | Verified; gate deferred |
| Invariants and scope | INV-1/2/3/4/5/6/7/9/10 preserved; no unauthorized retraining, provider change, schema change, or auto-approval path. | No retrain, threshold, schema, provider-router, artifact, DVC, or serving change. Grounding judge had no tools/decision authority; all calls routed through the gateway; synthetic data only. | Scope preserved across Stages 0–7. | Low | None. | Verified |
| Documentation and residuals | Current state, approved decisions, actual results, skips, limitations, and next-phase entry conditions agree. | This PIR, `stages_evidence.md`, `execution_plan.md`, `README.md`, `system_design.md`, roadmap, A-04 disclosure, and R-15 note updated at Stage 8. | Residuals: DVC clean-clone unverified; Gate 4 not passed; `main` unprotected (not merge-blocking). | Medium | Recorded as Phase 6 entry conditions / limitations. | Verified with residuals |

Phase status at close must distinguish **Decided**, **Implemented**, **Verified**, and **Signed Off**. Material findings must be remediated, explicitly accepted by the owner, or escalated before closure. No calibration, grounding, or population-performance claim may exceed the evaluation evidence.

**Close-out — 2026-12-09.** Phase 5 decisions D5-01…D5-06 are **Decided**; Stages 0–7 evidence is **Implemented** and **Verified** by the recorded gates, test runs, and CI results; Gate 4 is **Not passed** and owner-closed 2026-12-08; the PIR findings above are verified, owner-accepted, or recorded as Phase 6 entry limitations; and the owner **Signed Off** Phase 5 on 2026-12-09 (Gate 8 passed). No new ADR was required.

## References

- [Scoping document](../../grounding/scoping_doc.md)
- [Product requirements](../../grounding/prd.md)
- [Implementation roadmap](../../implementation_roadmap.md)
- [Architecture blueprint](../../architecture/blueprint.md)
- [Implemented system and ADR ledger](../../architecture/system_design.md)
- [Tier 3 persona architecture](../../architecture/tier3_persona_architecture.md)
- [Standing invariants](../../../../invariants.md)
- [Phase 4 stage evidence](../phase_4/stages_evidence.md)
- [Challenges & solutions guide](../../runbooks/challenges_and_solutions_guide.md)
- [Tier 1 calibration disclosure](../../evaluations/tier1_calibration_disclosure.md)
- [Phase 4 readiness/remediation record](../pre-phase_4_remediation/remediation_plan.md)
