# Technical Plan — 003 Tier 3 Divergence Gate

**Status:** APPROVED — owner approved 2026-12-02. Implementation remains blocked until the Phase 5 execution plan and Stage 0 gate are approved.
**Inputs:** `spec.md`; Phase 5 `implementation_plan.md` D5-01/D5-04/D5-05; P5-01 evidence SDD; Phase 5 `execution_plan.md`; PRD FR8/FR13; INV-4/5/6/9/10; ADR-004/005/006/034.

## 1. Objective and Scope

Evaluate whether the current Tier 3 persona configuration produces the intended structured divergence on authored cases, while distinguishing divergence-driven review from confidence-only review and execution failure.

This feature adds an offline scorecard and a bounded, explicitly invoked provider-backed candidate evaluation. It does not change the production divergence function, thresholds, gateway, persona prompts, or serving behavior, and it does not introduce a promotion registry.

## 2. Design

### 2.1 Offline evaluator

- Reuse the Phase 4 deterministic divergence and escalation functions. Never ask an LLM to score divergence.
- Load the versioned P5-01 manifest and each referenced `EvidenceBundle` v2 fixture.
- Score the existing provisional threshold for baseline, then produce a deterministic threshold sweep/operating-point report over the labeled cases.
- Report at minimum:
  - expected-diverge cases detected / expected-diverge cases with complete verdicts;
  - expected-converge cases flagged by the divergence threshold / expected-converge cases with complete verdicts;
  - per-case score, threshold outcome, expected review reasons, and case-set version.
- Keep overall human review separate from divergence false positives. A confidence-only or fallback review is not a divergence false positive. Incomplete execution has no divergence score and is excluded from divergence denominators.
- The proposed ≥90% detection level remains a candidate only. No numeric pass/fail bar or final threshold is selected by code before owner review.

### 2.2 Candidate evaluation record

The evaluation result is an auditable evidence record, not an automated serving action. It identifies:

- candidate Git commit and relevant Tier 3 config/prompt version;
- case-set and evaluator version;
- provider/model versions;
- per-case structured verdicts and expected labels;
- measured divergence, selected/configured threshold, expected/actual review reasons;
- case completion/failure, fallback events, gateway calls, provider attempts, token use, cost/unknown cost;
- aggregate detection/false-escalation metrics, limitations, and promotion-readiness recommendation.

Do not store raw prompts or unvalidated completion text. Retain only validated structured verdicts and the existing sanitized trace/event fields needed to explain the result.

### 2.3 Provider-backed run boundary

The approved initial qualification uses the 20-case P5-01 set:

| Bound | Approved value |
| --- | ---: |
| Cases | 20 |
| Gateway calls per case | ≤6 |
| Aggregate gateway-call ceiling | ≤120 |
| Provider attempts per gateway call | ≤2 under the current gateway config; aggregate outer bound 240 |
| Wall-clock per case | ≤60 seconds |
| Cost per case | ≤$0.05 |
| Aggregate cost stop threshold | $1.00 |

Invoke cases sequentially through the existing Tier 3 entry point and gateway. Stop starting new cases when known aggregate cost reaches `$1.00`, a case reports unknown cost, or an existing per-case bound fails. The current per-case cost check is post-run and cannot cancel in-flight calls: `$1.00` is therefore a **best-effort stop threshold**, not a guaranteed hard spend ceiling. Record any overrun and mark the candidate not promotion-ready.

The candidate run is manual/explicit only. Normal PR CI runs the offline evaluator and negative control, with no provider credentials or network calls. The qualification result does not itself promote or serve a candidate.

### 2.4 Threshold decision path

1. Run the offline scorecard against versioned expected labels.
2. Produce detection/false-escalation results and threshold candidates using the approved deterministic score.
3. Return the scorecard to the owner. Keep `.50` divergence and `.30` Tier 1 confidence provisional until the owner approves the numeric operating point and metric bars.
4. A scorecard with no acceptable operating point, missing cases, incomplete results, or unknown cost cannot be promotion-ready.

The 90% detection value is not an acceptance threshold. Do not optimize recall alone; report false divergence escalation separately and retain confidence/review reasons.

## 3. Affected Components

- Reuse P5-01's `tests/evaluation_support.py` and `tests/fixtures/tier3_golden_manifest.json`.
- Add a pure scorecard/threshold-sweep helper in `scripts/tier3_evaluation.py`, testable without providers.
- Add an explicit candidate runner in `scripts/evaluate_tier3_candidate.py`, using the existing Tier 3 entry point and gateway; no direct provider SDK.
- Add `tests/unit/test_tier3_evaluation.py` for deterministic metrics and negative controls.
- Add fake-gateway tests for candidate-run bounds, version metadata, unknown cost, and failure recording.
- Do not modify `src/agents/orchestration/divergence.py`, `escalation.py`, `params.yaml`, provider pins, or the serving workflow unless a test exposes a mismatch; stop and return for approval before changing those contracts.

These are proposed file boundaries for review, not new services or runtime promotion components.

## 4. Data and Control Flow

### Offline CI path

`versioned manifest → validated EvidenceBundle/verdict fixture → production divergence/escalation functions → deterministic scorecard → fail/pass control`

The deliberately non-divergent fixture/config must be rejected by the promotion-readiness evaluator. All expected labels and denominators are explicit. This path is hermetic.

### Provider-backed qualification path

`explicit command + approved candidate/version → 20 golden cases → existing Tier 3 runner/gateway → validated structured verdicts + sanitized traces → aggregate scorecard and budget status → owner review`

Any provider failure, incomplete report, fallback, unknown cost, or cap breach is recorded. It cannot be converted into a passing case or silently dropped.

## 5. Testing and Evaluation Strategy

- **Pure scorecard tests:** hand-computable scores, denominator handling, expected-converge/diverge classifications, and repeatable output.
- **Negative control:** all three personas produce a non-divergent result on expected-diverge cases; evaluator must not mark the candidate promotion-ready.
- **Reason separation:** confidence-only HITL is not counted as divergence false positive; incomplete cases are excluded from divergence metrics.
- **Threshold behavior:** exact `>=` boundary is tested using the production function; no test substitutes a new threshold.
- **Candidate runner:** fake gateway only for automated tests; exercise complete, gateway failure, fallback, unknown-cost, case cap, call cap, and aggregate stop behavior.
- **Live provider qualification:** run only under an approved explicit operation. Record versions and actual costs; never run in default PR CI.
- **Regression:** verify `success`, `escalate`, and `incomplete` semantics and `INV-10` no-auto-approval remain unchanged.

## 6. Security, Reliability, and Recovery

- Provider calls go through the existing gateway/circuit breaker; no new provider SDK or direct HTTP path.
- Synthetic/public evidence only; no credentials in fixtures, logs, reports, or command arguments.
- Candidate identity must be reproducible; refuse a provider-backed run with a dirty working tree or unidentifiable prompt/config version.
- Budget breach, unknown cost, or incomplete case blocks promotion-ready status. Because calls are not preempted in flight, report the actual post-run amount and any overrun.
- Output reports use sanitized attempts and validated structured verdicts; no raw completion text is stored.
- No model or prompt version is changed by this feature. Recovery is to discard only temporary evaluation outputs and correct the candidate evidence before rerunning under authorization.

## 7. Traceability and Risks

| Requirement | Plan coverage | Primary evidence |
| --- | --- | --- |
| P5-T3-01/02 | §§2.1, 4, 5 | Production scorer; deterministic offline replay |
| P5-T3-03/08 | §§2.1, 2.4, 5 | Explicit denominators, scorecard, owner-reviewed candidate threshold |
| P5-T3-04 | §§2.1, 5 | Deliberately non-divergent control rejected |
| P5-T3-05/06/09 | §§2.2–2.3, 4–6 | Versioned gateway-routed candidate evidence; no live PR calls; no LLM divergence judge |

| Risk | Control |
| --- | --- |
| Authored labels are not independent truth | Store label rationale and limitations; no population claim. |
| Low-confidence or fallback review is confused with divergence | Report review reasons separately; compute divergence false positives only from expected-converge cases and divergence reason. |
| Provider nondeterminism makes the same candidate appear inconsistent | Preserve each run/version/result; do not average away failures; require owner review. |
| Cost cap is treated as a hard ceiling despite post-run enforcement | State best-effort semantics; stop between cases, record overrun/unknown, fail readiness. |
| A live pass is mistaken for serving authorization | Report readiness evidence only; no registry, artifact promotion, or serving change. |

## 8. Decisions and Approval

- **Recommended:** use the existing deterministic scorer and escalation function, not a second implementation.
- **Approved:** offline CI controls plus versioned provider-backed candidate evaluation before promotion-ready status.
- **Approved budget:** 20 cases, 6 gateway calls/60 seconds/$0.05 per case, `$1.00` aggregate stop threshold; no hard in-flight cost guarantee.
- **Still unresolved by design:** final numeric threshold and acceptable false-escalation bar, to be decided after the scorecard is reviewed.
- **No new ADR proposed** by this plan. If threshold policy or promotion boundary changes materially, stop and return for a new decision.

**Approval:** Owner approved 2026-12-02. Stage 3 tasks T3G-T01…T04 were implemented 2026-12-05; on 2026-12-05 the owner approved the `0.50` operating point and the authored-set bars (7/7 detection, 0/13 false escalation), closing Gate 3. On 2026-12-07 the owner re-approved Gate 3 on the grounded `tier3-golden-v2` set with the same `0.50` operating point and bars, after the six engineered-diverge cases were re-authored, and again on `tier3-golden-v3` after the SC-13/SC-14 boundary pair was re-authored for live robustness.
