# Tasks — 003 Tier 3 Divergence Gate

**Status:** APPROVED — owner approved 2026-12-02. Stage 3 authorized and completed 2026-12-05; T3G-T01…T04 implemented, Gate 3 passed and was re-approved on `tier3-golden-v2` 2026-12-07; the subsequent boundary-robustness fix produced `tier3-golden-v3`, re-approved 2026-12-07. T3G-T05 (Stage 4) closed 2026-12-08 — Gate 4 not passed (candidate not promotion-ready; no clean primary-only run achievable on free-tier credentials). T3G-T06 (Stage 6) not started.

Phase-level order and gates are controlled by [`../execution_plan.md`](../execution_plan.md). These tasks implement only P5-03; provider-backed execution has an additional explicit run-authorization gate.

## T3G-T01 — Define deterministic scorecard semantics ✅ **Complete 2026-12-05**

- **Objective:** Calculate divergence detection and false divergence escalation without conflating other human-review reasons.
- **Requirements:** P5-T3-01/03/08/09.
- **Scope:** Implement pure aggregation over versioned expected labels and production divergence results; define denominators and exclude runtime-incomplete cases from divergence rates.
- **Dependencies:** Approved P5-03 plan; P5-01 case manifest.
- **Affected components:** `scripts/tier3_evaluation.py`; `tests/unit/test_tier3_evaluation.py`.
- **Done when:** Case-level outcomes and aggregates are deterministic; confidence-only review is not counted as divergence false positive; no LLM judge participates.
- **Validation:** Hand-computable unit cases, permutation/input-order stability, denominator edge cases, exact threshold boundary.
- **Evidence:** 14 focused tests cover denominators (rates are `None` when empty), case labels, `>=` boundary, confidence-only separation, order stability, and incomplete-case exclusion. No provider or gateway import is used.

## T3G-T02 — Replay the offline golden set ✅ **Complete 2026-12-05**

- **Objective:** Exercise production divergence/escalation behavior against the versioned case set without provider calls.
- **Requirements:** P5-T3-02/03/06.
- **Scope:** Load P5-01 cases and recorded structured verdicts; emit a versioned scorecard and limitations.
- **Dependencies:** T3G-T01; P5-01 Stage 1 gate.
- **Affected components:** `scripts/tier3_evaluation.py`; `tests/fixtures/tier3_golden_manifest.json`; offline evaluation tests.
- **Done when:** All eligible cases have a result; invalid/missing records fail closed; output includes case-set/evaluator versions and explicit denominators.
- **Validation:** Deterministic replay twice produces identical scorecard; no provider/network is called.
- **Evidence:** Replay of `tier3-golden-v1` with evaluator `tier3-offline-scorecard-v1` is reproducible: at threshold `0.50`, 7/7 expected-diverge detected, 0/13 divergence false escalations, 20/20 complete and label-matched.

## T3G-T03 — Prove non-divergent candidate rejection ✅ **Complete 2026-12-05**

- **Objective:** Verify an expected-diverge set with deliberately collapsed persona verdicts cannot be promotion-ready.
- **Requirements:** P5-T3-04/07/08.
- **Scope:** Add a fixture/control with unanimous persona verdicts on expected-diverge cases and exercise the scorecard failure path.
- **Dependencies:** T3G-T01/T02; approved labels.
- **Affected components:** `tests/unit/test_tier3_evaluation.py`.
- **Done when:** The candidate is not ready; detection and false-escalation measures are reported separately; no threshold is changed to force a pass.
- **Validation:** Run the negative control with the approved `0.50` threshold; assert failure/non-readiness and preserve exact score evidence.
- **Evidence:** A collapsed control (all personas `approve`, lean `0.0`) yields 0/7 detection at `0.50`. Under the owner-approved bars, `assess_candidate` returns not promotion-ready with `no_expected_diverge_detected` and `detection_below_approved_bar`; thresholds are unchanged.

## T3G-T04 — Produce operating-point evidence for owner review ✅ **Complete 2026-12-05**

- **Objective:** Return the divergence/false-escalation trade-off without silently deciding the final threshold.
- **Requirements:** P5-T3-03/07/08; D5-04.
- **Scope:** Generate the scorecard and candidate threshold sweep over the labeled case set, including the proposed ≥90% value as a candidate only.
- **Dependencies:** T3G-T02/T03.
- **Affected components:** `scripts/tier3_evaluation.py`; Phase 5 execution-plan Stage 3 record.
- **Done when:** Case-level scores, denominators, false-divergence counts, candidate operating points, and limitations are recorded; owner review decision is recorded before gate activation.
- **Validation:** Recompute from the same versioned inputs; confirm no population-performance assertion is emitted.
- **Evidence:** Full sweep (0.00–1.00 step 0.05) and scorecard are in `stages_evidence.md`. Owner decision 2026-12-05: operating point `0.50`, require 7/7 expected-diverge detection and 0/13 divergence false escalation on `tier3-golden-v1`. The separation gap is SC-13 `0.500000` vs SC-14 `0.496667`; the decision is authored-set only. Owner re-approval 2026-12-07 on `tier3-golden-v2` retained the `0.50` operating point and the same 7/7 and 0/13 bars after the six engineered-diverge cases were re-authored for evidence grounding. The same day, the boundary-robustness review found the v2 SC-13/SC-14 split depended on a `0.02` lean difference; `tier3-golden-v3` re-authored SC-13 as a clear divergence and SC-14 as a clear convergence (`0.550` vs `0.250`); the owner re-approved Gate 3 on v3 on 2026-12-07.

## T3G-T05 - Build bounded provider-backed candidate runner - **Closed 2026-12-08; Gate 4 not passed**

- **Objective:** Evaluate a changed candidate configuration on the full initial 20-case set and capture versioned evidence.
- **Requirements:** P5-T3-05/06/09.
- **Scope:** Add an explicit manual runner using the existing Tier 3 entry point and gateway; enforce the approved per-case limits and `$1.00` aggregate stop threshold; capture sanitized evidence.
- **Dependencies:** T3G-T01/T02; Stage 0 and Stage 3 gates; owner authorization for the specific run.
- **Affected components:** `scripts/evaluate_tier3_candidate.py`; fake-gateway tests.
- **Done when:** Candidate commit/config/model and case-set versions are recorded; ≤6 calls, 60 seconds, and $0.05 are applied per case; no further case starts after known aggregate cost reaches $1; unknown cost/breach produces no promotion-ready result.
- **Validation:** Fake-gateway tests cover success, gateway error, fallback, unknown cost, per-case limits, aggregate stop, and no raw completion retention. No live call in tests.
- **Evidence:** `scripts/evaluate_tier3_candidate.py` defaults to a no-call plan; `--execute` additionally requires `--acknowledge-budget 1.00` and a clean tree with a resolvable commit/prompt/config/provider/model identity. It refuses over-budget caps, over-20-case sets, unknown cost, fallback use, per-case bound breaches, and aggregate-stop remainder, and marks each not promotion-ready. `tests/unit/test_evaluate_tier3_candidate.py` has 20 passing fake-gateway tests; full suite 474 passed / 5 skipped. The authorized live run completed 20/20 cases with 60 gateway calls, no fallback, no unknown cost, and `$0.0300266` known cost; it detected `0/7` expected-diverge cases and was not promotion-ready. Gate 4 is evaluated as bounded and attributable, but not passed. The owner-authorized v2 re-run on 2026-12-07 stopped fail-closed at `cost_unknown` after 6 cases (5 complete, 1 incomplete) with fallback use, so it does not qualify the candidate and is not comparable to the v1 result. On 2026-12-07 the owner authorized the versioned `tier3-prompts-v2` revision (lean calibration plus per-persona decision rubrics) for implementation; offline validation passed (18 prompt/isolation tests, full suite 482 passed / 5 skipped, Ruff/Pyright/module-size clean). On 2026-12-08 the authorized live run completed 20/20 cases on `tier3-golden-v3` at commit `b40c448` with `$0.028489` known cost and no unknown cost, but detected `5/7` expected-diverge cases, falsely escalated `SC-16` (`1/13`), and used the fallback provider on 12 cases. After the owner authorized `--call-delay-s` intra-case pacing, the paced rerun at commit `ee168c6` again detected `5/7` (SC-03 `0.325`, SC-18 `0.352` missed) with `0/13` false escalation and `$0.027095` known cost, but used fallback on 14/20 cases. Gate 4 is not passed. Subsequent authorized swap attempts (Groq primary at `205d502`/`343d2de`) aborted incomplete — Groq `gpt-oss-20b` intermittently returns `invalid_provider_response`; a route-label fix (`343d2de`) now sets `fallback_used` from the attempt route. A Gemini-primary rerun at `343d2de` with `--case-delay-s 60 --call-delay-s 15` stopped at SC-04 on a 60s time breach (pacing + slow fallback calls) with fallback on 2/4 cases. A clean primary-only run is not achievable with the current free-tier credentials.

## T3G-T06 — Verify CI remains offline and complete

- **Objective:** Make offline controls part of the existing CI test run without secrets, DVC data, or provider access.
- **Requirements:** P5-T3-02/04/06.
- **Scope:** Ensure scorecard and non-divergent negative-control tests are collected by the default `pytest tests/` command; do not add live tests to CI.
- **Dependencies:** T3G-T01…T03; Phase 5 Stage 0.
- **Affected components:** `tests/unit/test_tier3_evaluation.py`; `.github/workflows/ci.yml` only if Stage 0 proves the current test job does not collect them.
- **Done when:** Offline CI detects the non-divergent control; default CI requires no provider credentials or DVC pulls; merge-blocking claims match verified required-check settings.
- **Validation:** Focused tests and `uv run pytest tests/ -v`; record skips and status.

## Traceability

| Requirement | Task | Validation |
| --- | --- | --- |
| P5-T3-01/02/03/09 | T3G-T01/T02 | Deterministic production scorer replay and metric tests |
| P5-T3-04 | T3G-T03 | Collapsed candidate is not promotion-ready |
| P5-T3-05/06 | T3G-T05/T06 | Versioned gateway-run evidence; normal CI offline |
| P5-T3-07/08 | T3G-T03/T04 | Provisional thresholds retained; candidate target reported, not silently adopted |
