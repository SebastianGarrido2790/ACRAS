# ACRAS Phase 5 — Evaluation Harness & Governance Gates

**Status:** Phase 5 decisions and all four feature SDD packages are approved. Stage 0 / Gate 0 passed 2026-12-03; Stage 1 / Gate 1 passed 2026-12-04; Stage 2 / Gate 2 passed 2026-12-04; Stage 3 / Gate 3 passed 2026-12-05 and was re-approved on `tier3-golden-v2` and `tier3-golden-v3` on 2026-12-07. Stage 4 closed 2026-12-08 (Gate 4 not passed). Stage 5 / Gate 5 passed 2026-12-09 (grounding qualification completed; no gate added). Stage 6 / Gate 6 passed 2026-12-09 (offline controls wired into CI; `main` verified unprotected). Stage 7 / Gate 7 passed 2026-12-09 (integrated acceptance; one independent Tier 3 fail-open mutation detected and restored). Stage 8 / Gate 8 passed 2026-12-09 with owner sign-off; **Phase 5 is closed** and Phase 6 may start.

## Feature-Level SDD Integration

```text
reports/docs/phases/phase_5/
├── implementation_plan.md
├── execution_plan.md
├── stages_evidence.md         # Detailed stage records and gate evidence
├── 001-evaluation-evidence/
│   ├── spec.md                 # APPROVED 2026-12-02
│   ├── plan.md                 # APPROVED 2026-12-02
│   └── tasks.md                # APPROVED 2026-12-02
├── 002-tier1-promotion-ci-gate/
│   ├── spec.md                 # APPROVED 2026-12-02
│   ├── plan.md                 # APPROVED 2026-12-02
│   └── tasks.md                # APPROVED 2026-12-02
├── 003-tier3-divergence-gate/
│   ├── spec.md                 # APPROVED 2026-12-02
│   ├── plan.md                 # APPROVED 2026-12-02
│   └── tasks.md                # APPROVED 2026-12-02
└── 004-grounding-qualification/
    ├── spec.md                 # APPROVED 2026-12-03
    ├── plan.md                 # APPROVED 2026-12-03
    └── tasks.md                # APPROVED 2026-12-03
```

Feature sequencing: P5-01 establishes evidence contracts before P5-02/P5-03. P5-02 and P5-03 have independent deterministic gate controls, but the integrated CI stage waits for both. P5-04 is a bounded qualification only and cannot change the Tier 3 divergence gate.

Feature lifecycle: `specification → human approval → plan → tasks → implementation → validation`. Plan/tasks are intentionally not drafted until the respective spec is approved and blocking decisions are resolved.

Contents:

- `implementation_plan.md` — approved Phase 5 decisions D5-01…D5-06, current-state audit, accepted feature register, and Post-Implementation Review.
- `execution_plan.md` — sequential stages 0–8, gates, selective falsification, global controls, acceptance evidence, and phase sign-off.
- `stages_evidence.md` — detailed Stage 0 verification results and the record template for later stage evidence.
- `001-evaluation-evidence/` — P5-01: separate versioned Tier 1 gate-control and Tier 3 persona-evaluation evidence:
  - `spec.md` — approved evidence requirements, labels, provenance, constraints, and acceptance criteria.
  - `plan.md` — approved evidence format, 20-case initial Tier 3 set, validation boundaries, and traceability.
  - `tasks.md` — EV-T01…EV-T05 mapped to evidence requirements and validation.
  - `golden-set-remediation-proposal.md` — proposed re-authoring of six engineered-diverge cases so each expected stance is evidence-grounded; awaiting owner decision.
- `002-tier1-promotion-ci-gate/` — P5-02: CI evidence that the existing Tier 1 dual gate blocks artifact export:
  - `spec.md` — approved FR12 scope and fail/pass behavior.
  - `plan.md` — approved dataset-independent export-path controls using the existing thresholds.
  - `tasks.md` — T1G-T01…T1G-T04 mapped to controls and CI verification.
- `003-tier3-divergence-gate/` — P5-03: offline divergence evaluation and versioned provider-backed candidate qualification:
  - `spec.md` — approved deterministic evaluation boundary and open numerical criteria.
  - `plan.md` — approved 20-case, `$1` best-effort qualification budget; final operating point remains evidence-gated.
  - `tasks.md` — T3G-T01…T3G-T06 mapped to scoring, qualification, and offline CI.
- `004-grounding-qualification/` — P5-04: bounded qualitative-grounding qualification only:
  - `spec.md` — approved qualification scope; no release gate is approved.
  - `plan.md` — approved 10-case, `$0.50` best-effort budget; judge repeatability is not measured.
  - `tasks.md` — GRQ-T01…GRQ-T05 mapped to claim controls, bounded evaluation, and owner review.

Scope boundary: Phase 5 evaluates and enforces the existing Tier 1 calibration/discrimination and Tier 3 divergence rules. It preserves the frozen Tier 1 model and thresholds, does not change Tier 2 or the evidence-bundle schema, does not add a Tier 3 promotion registry, and does not add a qualitative grounding gate. Tier 3’s final operating threshold and false-escalation bar remain pending scorecard evidence and owner review.

- Stage 0 passed with the baseline suite at 402 passed / 5 skipped, Ruff, Pyright, and module-size checks passing; the three Docker container tests passed in a follow-up run once Docker was available. The Great Expectations non-mutation test passed. 

- Stage 1 closed on 2026-12-04 with Gate 1 passed: the evidence validator, versioned Tier 1 synthetic gate controls, the 20-case Tier 3 golden manifest, separation/fail-closed tests, and the provenance/limitations record are complete, with 32 focused evidence tests passing and the full suite at 434 passed / 5 skipped. 

- Stage 2 closed on 2026-12-04 with Gate 2 passed: passing, high-AUC/miscalibrated, chance-AUC, and invalid-input controls exercise the production export guard, with 6 export-control tests and the full suite at 440 passed / 5 skipped. GitHub Actions run `47430533805` passed all jobs; required-check policy remains unverified. 

- Stage 3 closed on 2026-12-05 with Gate 3 passed: the offline evaluator reports 7/7 detection and 0/13 divergence false escalation at the owner-approved `0.50` operating point, with 14 focused tests and the full suite at 454 passed / 5 skipped. The authored separation gap is narrow (SC-13 `0.500000` vs SC-14 `0.496667`); this is authored-set evidence, not a population claim. No provider call, training, artifact promotion, or DVC reproduction has been performed. Gate 3 was re-approved on `tier3-golden-v2` on 2026-12-07 after six engineered-diverge cases were re-authored for evidence grounding; the offline scorecard still reports 7/7 detection and 0/13 false escalation at `0.50`. A live-robustness review then showed the v2 SC-13/SC-14 boundary depended on a `0.02` lean difference; the owner authorized `tier3-golden-v3`, which makes SC-13 clearly divergent and SC-14 clearly convergent, yielding 7/7 and 0/13 with a `0.30` margin. The owner re-approved Gate 3 on v3 on 2026-12-07. The owner then authorized the versioned `tier3-prompts-v2` candidate revision (lean calibration plus per-persona decision rubrics); the authorized 2026-12-08 live run completed 20/20 on `tier3-golden-v3` at commit `b40c448` (`5/7`, `1/13`, fallback on 12), and a paced rerun at `ee168c6` reported `5/7`, `0/13`, fallback on 14/20 at `$0.027095` known cost, so Gate 4 remains unpassed. Groq-primary swap attempts (`205d502`, `343d2de`) aborted incomplete (intermittent Groq invalid responses; route-label fix at `343d2de`) and a Gemini-primary rerun stopped on a pacing time breach, so no clean primary-only run is achievable with free-tier credentials. 

- Stage 4 closed 2026-12-08 by owner decision; Gate 4 not passed. The separately authorized v2 Stage 4 re-run on 2026-12-07 stopped fail-closed at `cost_unknown` after 6 cases (5 complete, 1 incomplete) with fallback use, so it does not qualify the candidate. 

- Stage 5 passed 2026-12-09 with Gate 5: the owner-authorized grounding qualification ran 10/10 cases at commit `e6519a1` within the `10-completion` / `$0.50` budget (`$0.001708` known, 13 provider attempts, fallback on 3), with the deterministic baseline exact on 8/8 assessable cases and the gateway judge matching all 10 authored labels (0 missed support, 0 false support, 0 uncertain). Judge repeatability is not measured, the set is synthetic, and no qualitative grounding gate was added; the recorded recommendation is to defer a mandatory grounding gate. 

- Stage 6 passed 2026-12-09 with Gate 6: the CI `test` job now has an explicit offline gate-control step (Tier 1 pure/export, Tier 3 evaluator, evidence contract, GX non-mutation, grounding) that runs 101 tests with 0 skips in ~9 s and fails on any nonzero pytest exit; the full suite is 531 passed / 5 skipped, Ruff/Pyright/module-size are clean, the GX tracked suite is unmutated, and `main` is verified unprotected (so no merge-blocking claim). Remote CI run `48388793294` on `18c8e22` completed successfully with the new step. 

- Stage 7 passed 2026-12-09 with Gate 7: integrated acceptance re-ran the full suite (531 passed / 5 skipped), Ruff, Pyright, module size, and the P5-02/P5-03/P5-04 acceptance selection (63 passed); a fresh-context review corrected an initial over-escalation mutation to a fail-open evaluator mutation (`detected = expected_diverge`), which the collapsed-candidate negative control and the CI gate step both detected (exit 1); the mutation was restored (`46 passed`, exit 0), the worktree removed, and no mutation was committed. Gate 4 remains not passed and no promotion-ready candidate is claimed.

- Stage 8 passed 2026-12-09 with Gate 8: the PIR, ADR ledger, implemented-state record, roadmap, A-04 disclosure, and R-15 status were reconciled against Stage 0–7 evidence. No new or amended ADR was required (the accepted ledger `ADR-001…ADR-034` is unchanged), no code/prompt/threshold/model/artifact/DVC/serving change was made, and the owner signed off Phase 5 after reviewing the exit criteria and residuals. Phase 5 is closed; Phase 6 may start with Gate 4 still not passed and no promotion-ready Tier 3 candidate claimed.

Known limitations: the configured DVC remote is absent and no `dvc.lock` exists, so clean-clone reproduction is unverified. Repository required-check settings are now verified: `main` is not branch-protected and has no required status checks, so a failing CI job is observable but does not block merges. The `$1` and `$0.50` qualification budgets are post-run stop thresholds, not hard in-flight spend ceilings. Tier 1 has no new independent calibration estimate.
