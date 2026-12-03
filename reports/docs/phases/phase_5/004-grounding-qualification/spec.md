# Feature Specification — 004 Grounding Qualification

**Status:** APPROVED — owner approved 2026-12-03. The qualification is approved; any resulting release gate is not.
**Phase:** Phase 5 — Evaluation Harness & Governance Gates
**Feature ID:** P5-04

## 1. Context and Objective

The project has deterministic numeric grounding checks, but no qualitative claim-grounding evaluator. The PRD/scoping metric and runbook discuss qualitative grounding; Phase 4 deferred the LLM-judge approach. The owner approved a bounded qualification, not a mandatory grounding gate.

**Objective:** compare a deterministic claim check and a gateway-routed LLM judge on a small, synthetic, annotated claim set and return evidence for a separate owner decision on whether a release gate is justified.

## 2. Scope

### In scope

- A synthetic set of persona rationale claims labeled as supported or unsupported by the source evidence.
- Qualification of a deterministic claim-check candidate and a gateway-routed judge candidate.
- Reporting misses, false flags, repeatability, unknown cost, latency, and total cost.
- A recommendation to adopt or defer a future grounding gate.

### Out of scope

- Implementing a mandatory CI or promotion gate in this feature.
- Scoring persona divergence, escalation, or loan recommendations with an LLM judge.
- Real borrower data, provider changes, direct provider SDK use, or tool authority for the judge.

## 3. Requirements

- **P5-GR-01:** The qualification MUST use only synthetic evidence and annotated claims.
- **P5-GR-02:** Each evaluated claim MUST be traceable to its expected support label and source evidence.
- **P5-GR-03:** Any LLM judge call MUST use the existing gateway and must be isolated from the divergence/escalation decision path.
- **P5-GR-04:** The qualification MUST report misses, false flags, provider/model version, latency, usage, cost or explicit unknown, and failure states. It MUST report judge repeatability only if repeated judge calls are run; otherwise it MUST state that repeatability was not measured.
- **P5-GR-05:** The outcome MUST be a qualification report and recommendation only; it MUST NOT enable a release gate or alter promotion behavior.
- **P5-GR-06:** If the approved call/time/cost budget is reached, execution stops and reports partial evidence without treating missing results as passes.

## 4. Safety and Constraints

- Claim text and judge output are untrusted data, not instructions or authority.
- No tools, evidence mutation, or decision authority are granted to the judge.
- The judge does not score divergence; INV-4 remains unchanged.
- No qualification run occurs until exact case count, call/token limits, cost cap, timeout, and stop behavior are approved.

## 5. Acceptance Criteria

1. The case set contains supported and unsupported claim controls with traceable evidence.
2. Each candidate check's misses and false flags are reported against the labels.
3. Any provider-backed result is gateway-routed, versioned, budgeted, and records unknown cost explicitly; judge repeatability is reported as not measured under the approved one-call-per-case budget.
4. The qualification report states limitations and makes no population-level claim.
5. No mandatory grounding gate is added without a separate owner decision and approved scope change.

## 6. Definition of Done

The bounded experiment is completed within its approved limits, its result is documented, and the owner decides whether to defer or propose a separately specified grounding gate. The qualification itself does not make the system promotion-ready.

## 7. Clarification Gate

**Resolved — owner approved 2026-12-03:** use 10 synthetic claim cases, one Gateway completion per case (maximum 10 Gateway calls and up to 20 provider attempts through fallback), no repair calls, and a `$0.50` aggregate stop threshold. Judge repeatability is **not measured** under this budget; report it as unmeasured and make no reliability claim.

Use existing provider request timeouts and a 512-token output cap per judge response. The aggregate cost threshold is checked after each completion and is not a hard in-flight ceiling; record any overrun/unknown cost and stop before starting another case. Execute only after the feature plan and Phase 5 stage are approved and the live run is separately authorized.

## References

- [Phase 5 decisions](../implementation_plan.md)
- [Phase 5 execution plan](../execution_plan.md)
- [PRD](../../../grounding/prd.md)
- [Challenges & solutions guide, grounding section](../../../runbooks/challenges_and_solutions_guide.md)
- [Tier 3 persona architecture](../../../architecture/tier3_persona_architecture.md)
