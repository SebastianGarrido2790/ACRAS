# Technical Plan — 004 Grounding Qualification

**Status:** APPROVED — owner approved 2026-12-03. Live execution remains separately authorized.
**Inputs:** `spec.md`; Phase 5 `implementation_plan.md` D5-06; Phase 5 `execution_plan.md`; P5-01 evidence contract; PRD auditability/success metrics; INV-1/2/4/6; ADR-002/004/006/034.

## 1. Objective and Scope

Run the approved, bounded experiment to compare a minimal deterministic claim check with a gateway-routed LLM judge on synthetic claims. Return evidence and a recommendation only. This feature does not add a release gate.

## 2. Experiment Design

### 2.1 Synthetic claim set

Use 10 claim cases, balanced between supported and unsupported, drawn only from synthetic P5-01 evidence bundles. Each case records:

- stable case ID, claim text, support label, and label rationale;
- source EvidenceBundle version and field(s) that support or contradict the claim;
- claim class: numeric, categorical/field-based, or qualitative;
- case-set version.

The judge receives the claim and allowed source evidence, but not the expected label or label rationale. No real company/customer data is included.

### 2.2 Candidate checks

1. **Deterministic baseline:** compare numeric and categorical assertions against explicitly referenced typed fields using exact normalized values. For general semantic claims that cannot be checked deterministically, return `unassessable`; do not infer support from wording overlap.
2. **LLM judge candidate:** one Gateway completion per claim case using the existing provider configuration, structured output (`supported`, `unsupported`, `uncertain`), and cited source-field identifiers. Use no tools, no evidence mutation, no repair call, and no direct provider client. Parse/validate the result; invalid output is a failed/uncertain case, not a pass.

Both checks are compared to the authored labels. Report misses and false flags separately. With one judge call per case, judge repeatability is **not measured**; report it as not measured and make no reliability claim. Repeating identical deterministic checks may verify that the baseline is stable, but does not establish LLM repeatability.

### 2.3 Approved run budget and stop behavior

| Bound | Approved value |
| --- | ---: |
| Synthetic claims | 10 |
| Gateway completions | At most 10 (one per case; no repair) |
| Provider attempts | At most 20 under the current two-attempt gateway route |
| Output tokens | Proposed 512 per judge response |
| Provider timeout | Existing pinned provider timeout |
| Aggregate cost stop threshold | $0.50 |

Run only through the existing gateway and only after the feature plan and Phase 5 stage are approved and the owner separately authorizes the live run. Evaluate cases sequentially. Stop starting new cases when known aggregate cost reaches `$0.50`, cost becomes unknown, or a request/response fails validation. The aggregate cost threshold is checked after each completion and is not a hard in-flight ceiling; record any overrun/unknown cost and stop before starting another case.

The current gateway tries at most the primary and fallback providers per completion. Any fallback, failure, or unknown cost is recorded. No application-level repair call is made.

## 3. Result Record and Control Flow

1. Validate the synthetic claim manifest and resolve each referenced bundle field.
2. Run the deterministic baseline without network access.
3. After explicit run authorization, send each claim/evidence pair through `GatewayService.complete`; use structured output and validate the parsed verdict.
4. Record candidate commit/config/provider/model, case-set version, per-case label/result/citations, gateway attempts, latency, usage, cost or unknown, and any failure.
5. Compute descriptive false-support and missed-support counts/rates with explicit denominators. Mark partial, invalid, or unknown-cost evaluations incomplete.
6. Write a concise qualification report and recommendation. Do not set a serving flag, alter CI, or enable a grounding gate.

## 4. Affected Components

- Add `tests/fixtures/grounding_qualification_cases.json`.
- Add `scripts/evaluate_grounding_candidate.py` as an explicit, manually invoked qualification runner.
- Add `tests/unit/test_grounding_qualification.py` for manifest, deterministic baseline, output validation, and fake-gateway behavior.
- Reuse the P5-01 case-loading/evidence support where appropriate.
- Use existing gateway contracts/configuration; no new provider SDK, dependency, registry, or CI live-call job.
- Record actual results and limitations in the Phase 5 execution plan's Stage 5 record.

These boundaries are proposed for review; no code is authorized by this plan.

## 5. Testing and Evaluation Strategy

- **Case contract:** ten unique cases, five supported and five unsupported; source fields and labels are required; malformed or missing evidence fails closed.
- **Deterministic baseline:** exact numeric/categorical matches are recognized; unsupported values fail; general semantic claims return `unassessable`; repeated deterministic evaluation produces identical output.
- **Judge output:** fake-gateway tests for each output class, invalid schema, wrong/missing citations, gateway failure, fallback, and unknown cost; no network in tests.
- **Budget behavior:** one Gateway completion per case; no application-level repair; stop before another case on known aggregate threshold/unknown cost; record any in-flight overrun.
- **Scoring:** confusion counts and rates use the ten annotated labels and explicit denominators; no population claim.
- **Authority/security:** claims and judge outputs remain untrusted; no tools or action authority; no judge involvement in divergence or HITL.
- **Live run:** manual only after plan approval and explicit authorization; record sanitized results, never secrets or real PII.

## 6. Risks, Recovery, and Traceability

| Risk | Control |
| --- | --- |
| Ten authored cases provide weak evidence | Treat as a bounded qualification, not a quality guarantee; document misses and limitations. |
| Deterministic string/number matching is mistaken for semantic grounding | Restrict it to explicit typed-field assertions; return `unassessable` otherwise. |
| Single judge output is mistaken for repeatability | State repeatability is not measured under the approved budget. |
| Aggregate cost is overrun by an in-flight call | Stop launching cases after threshold/unknown cost; record actual overrun and mark result incomplete. |
| Qualification is mistaken for a release gate | Report recommendation only; any gate requires a separate owner decision and approved scope change. |

| Requirement | Plan coverage | Primary evidence |
| --- | --- | --- |
| P5-GR-01/02 | §§2.1/3 | Versioned annotated synthetic cases and source-field references |
| P5-GR-03/05 | §§2.2/3/5 | Gateway-only judge; result does not enable a gate |
| P5-GR-04 | §§2.2/3/5 | Misses/false flags, run metadata, cost, failures, and repeatability limitation |
| P5-GR-06 | §§2.3/5 | Stop behavior, partial result, and unknown-cost handling |

## 7. Decisions and Approval

- **Recommended:** five supported and five unsupported cases; one Gateway completion per case; no repair calls.
- **Approved:** 10 cases, at most 10 Gateway calls/20 provider attempts, and a `$0.50` aggregate stop threshold. Repeatability is reported as unmeasured.
- **Proposed detail:** cap judge output at 512 tokens and return one structured classification with source-field citations.
- **No new ADR proposed.** No mandatory gate or production behavior changes.

**Approval:** Owner approved 2026-12-03. Tasks are approved for the P5-04 scope; a live qualification run still requires Stage 0 and separate run authorization.
