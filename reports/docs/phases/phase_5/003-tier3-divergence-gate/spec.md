# Feature Specification — 003 Tier 3 Divergence Gate

**Status:** APPROVED — owner approved 2026-12-02; planning authorization only.
**Phase:** Phase 5 — Evaluation Harness & Governance Gates
**Feature ID:** P5-03

## 1. Context and Objective

Phase 4 implemented a deterministic divergence function and offline replay over five synthetic fixtures. The divergence and Tier 1 confidence values remain provisional. Recorded verdict replay verifies the evaluator, but does not establish that changed prompts/model settings produce diverse live outputs.

**Objective:** evaluate expected-converge and engineered-diverge cases using the production deterministic scorer, expose the trade-off between detection and false escalation, and require a versioned candidate evaluation before a Tier 3 configuration is considered promotion-ready.

## 2. Scope

### In scope

- Offline evaluation of versioned Tier 3 cases using recorded structured persona verdicts.
- A non-divergent negative control proving the gate rejects a candidate that fails the approved criterion.
- A provider-backed, bounded qualification for changed prompt/model candidates before promotion-ready status; not part of routine PR CI.
- Case-level and aggregate reporting of expected labels, divergence, detection, and false escalation.

### Out of scope

- Changing the Phase 4 divergence formula, confidence proxy, or `.30` provisional confidence threshold.
- LLM judgment of divergence or narrative similarity.
- A Tier 3 model registry or new serving-promotion service.
- Routine live provider calls in PR CI.
- Population-performance claims from the authored golden set.

## 3. Requirements

- **P5-T3-01:** The evaluator MUST call the existing deterministic divergence/escalation behavior over structured `PersonaVerdict` fields and preserve the approved `>=` threshold semantics.
- **P5-T3-02:** Offline CI MUST replay versioned expected-converge and engineered-diverge cases without a provider call.
- **P5-T3-03:** The evaluator MUST report expected label, observed divergence outcome, detection count/rate, and false escalation among expected-converge cases with explicit denominators.
- **P5-T3-04:** A deliberately non-divergent candidate MUST NOT be labeled promotion-ready.
- **P5-T3-05:** A changed prompt/model candidate MUST have a versioned provider-backed evaluation result before it is described as promotion-ready. The evaluation MUST record case-set, prompt/config, provider/model, verdict, metric, call, token, cost/unknown-cost, and failure evidence.
- **P5-T3-06:** Normal CI MUST NOT require provider credentials or live provider access.
- **P5-T3-07:** The `.50` divergence threshold and `.30` confidence threshold remain provisional unless separately approved after evidence review.
- **P5-T3-08:** The proposed `>=90%` detection level is a candidate evaluation bar only, not a final pass threshold. The owner will review it with the false-escalation results before any final bar is adopted.
- **P5-T3-09:** No result may use an LLM judge to compute divergence; all provider calls use the existing gateway.

## 4. Failure and Safety Behavior

- Missing, invalid, or unversioned cases cannot produce a promotion-ready result.
- A provider error, exceeded budget, or unknown cost is surfaced; it is not treated as a passing evaluation.
- A scorecard with no acceptable operating point is returned to the owner. The threshold is not weakened to obtain a pass.
- `success` remains convergence status only; the system never approves a loan.

## 5. Acceptance Criteria

1. Offline evaluation is deterministic and reports both expected-diverge detection and expected-converge false escalation.
2. The deliberately non-divergent control is rejected.
3. Results identify the exact case-set and evaluator/config versions.
4. Provider-backed candidate evaluation, when authorized, is bounded, gateway-routed, and versioned; routine CI remains offline.
5. The owner reviews the scorecard and records the final numeric criterion before the gate is activated as a promotion criterion.
6. No population-calibration or production-quality claim is made from the synthetic golden set.

## 6. Definition of Done

The offline evaluator, negative control, versioned candidate evidence contract, and owner review path are approved and verified. The final numeric gate is not active until its target and operating point are separately approved from evidence.

## 7. Clarification Gate

- The ≥90% detection level remains an evaluation hypothesis, per the owner's 2026-12-02 choice; it is not a pass/fail requirement yet.
- The final false-escalation limit and selected numerical operating point are unresolved until the labeled cases are scored and reviewed.
- **Resolved — provider-backed qualification budget, owner approved 2026-12-02:** evaluate 20 cases; at most 6 gateway calls per case (120 total), at most 60 seconds and $0.05 per case, and a $1.00 aggregate stop threshold. With up to 2 provider attempts per gateway call, the outer bound is 240 provider attempts. Because the current per-case cost check is post-run, this is not a hard in-flight spend ceiling: stop before starting another case when known spend reaches the threshold, record any current-case/unknown-cost overrun, and do not mark the candidate promotion-ready.
- Verify repository required-check settings before claiming a failing CI job blocks a merge.

## References

- [Phase 5 decisions](../implementation_plan.md)
- [Phase 5 execution plan](../execution_plan.md)
- [PRD FR8/FR13](../../../grounding/prd.md)
- [Phase 4 evidence](../../phase_4/stages_evidence.md)
- [Tier 3 divergence implementation](../../../../../src/agents/orchestration/divergence.py)
- [Tier 3 escalation implementation](../../../../../src/agents/orchestration/escalation.py)
- [Tier 3 persona architecture](../../../architecture/tier3_persona_architecture.md)
