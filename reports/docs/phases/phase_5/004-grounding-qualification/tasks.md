# Tasks — 004 Grounding Qualification

**Status:** APPROVED — owner approved 2026-12-03. GRQ-T01–T04 implemented offline and GRQ-T05 executed 2026-12-09 under explicit authorization; Stage 5 / Gate 5 passed 2026-12-09. This qualification adds no release gate.

Phase-level order and gates are controlled by [`../execution_plan.md`](../execution_plan.md). These tasks implement only P5-04; they do not add a release gate.

## GRQ-T01 — Author the synthetic claim set

- **Objective:** Create a reviewable 10-case set of supported and unsupported claims.
- **Requirements:** P5-GR-01/02.
- **Scope:** Add five supported and five unsupported synthetic claims with stable IDs, claim type, label rationale, source-bundle version, and source-field references.
- **Dependencies:** Approved P5-04 plan; P5-01 case/evidence contract.
- **Affected components:** `tests/fixtures/grounding_qualification_cases.json`.
- **Done when:** Ten unique cases validate and each expected label can be checked against the referenced synthetic evidence.
- **Validation:** Manifest integrity and label/source review; no real PII.

## GRQ-T02 — Implement the deterministic baseline

- **Objective:** Establish a low-cost, repeatable comparison for claims directly checkable from typed evidence.
- **Requirements:** P5-GR-02/04.
- **Scope:** Recognize exact normalized numeric/categorical assertions against declared fields; return `unassessable` for general semantic claims.
- **Dependencies:** GRQ-T01.
- **Affected components:** `scripts/evaluate_grounding_candidate.py`; `tests/unit/test_grounding_qualification.py`.
- **Done when:** Supported, unsupported, and unassessable cases are distinguished; repeated deterministic runs return identical outputs.
- **Validation:** Unit tests for exact matches, mismatches, missing fields, and unassessable claims.

## GRQ-T03 — Add the gateway-routed judge path

- **Objective:** Compare the LLM judge with the deterministic baseline without expanding judge authority.
- **Requirements:** P5-GR-03/04/05.
- **Scope:** One Gateway completion per claim, structured classification with source-field citation, temperature zero, proposed 512-token output cap, no repair call.
- **Dependencies:** GRQ-T01/T02; approved P5-04 plan.
- **Affected components:** `scripts/evaluate_grounding_candidate.py`; fake-gateway tests.
- **Done when:** All judge calls route through the gateway; invalid output, missing citation, provider failure, and unknown cost are explicit non-passing outcomes; no raw prompt/completion is logged.
- **Validation:** Fake-gateway tests only; no live provider call.

## GRQ-T04 — Bound the runner and report qualification results

- **Objective:** Enforce the approved 10-call/$0.50 stop threshold and produce a descriptive scorecard.
- **Requirements:** P5-GR-04/06.
- **Scope:** Run sequentially; stop before another case on known aggregate cost threshold, unknown cost, or failure; report misses, false flags, usage/cost, provider/model, and repeatability as unmeasured.
- **Dependencies:** GRQ-T01…T03.
- **Affected components:** `scripts/evaluate_grounding_candidate.py`; `tests/unit/test_grounding_qualification.py`.
- **Done when:** Budget stops are tested; an in-flight overrun is recorded as incomplete; ten case outcomes and explicit denominators appear in the report; no gate status is emitted.
- **Validation:** Fake-gateway tests for threshold reached, unknown cost, provider error, and partial report.

## GRQ-T05 — Run the authorized qualification and record the owner decision

- **Objective:** Gather the bounded evidence and recommend defer/adopt for a future grounding gate.
- **Requirements:** P5-GR-04/05/06.
- **Scope:** Execute only after plan approval and separate operation-scoped authorization; store sanitized evidence and recommendation in the Phase 5 execution plan's Stage 5 record.
- **Dependencies:** GRQ-T04; Phase 5 Stage 0/Stage 5 gates; provider credentials available out of band.
- **Affected components:** Phase 5 execution-plan Stage 5 record; no production-serving component.
- **Done when:** The approved budget is respected or an overrun is fully recorded; limitations and repeatability-not-measured status are explicit; owner records whether to defer or propose a separate gate.
- **Validation:** Verify run metadata, budget accounting, no secret leakage, and no CI/serving behavior change.

## Traceability

| Requirement | Task | Validation |
| --- | --- | --- |
| P5-GR-01/02 | GRQ-T01/T02 | Supported/unsupported claims map to synthetic evidence |
| P5-GR-03 | GRQ-T03 | Gateway-only request; judge has no tools/decision authority |
| P5-GR-04 | GRQ-T02…T05 | Miss/false-flag metrics, limitations, repeatability not measured |
| P5-GR-05 | GRQ-T04/T05 | Recommendation only; no release gate emitted |
| P5-GR-06 | GRQ-T04/T05 | Stops on budget/unknown cost; partial runs never pass |

## Completion evidence — 2026-12-09

Offline: 43 focused tests, full suite 531 passed / 5 skipped, Ruff and Pyright clean on new/changed files. Live (GRQ-T05): commit `e6519a1`; `grounding-qualification-v1`; `grounding-qualification-eval-v1`; `gemini/gemini-2.5-flash` primary, `groq/openai/gpt-oss-20b` fallback; 10/10 complete; 10 gateway calls / 13 provider attempts; 3,304 tokens; `$0.001708` known cost; fallback on 3 cases; total latency 13,937.9 ms. Deterministic baseline: 0 missed support and 0 false support on 8 assessable cases, 2 unassessable. Judge: 0 missed support, 0 false support, 0 uncertain on 10 cases; repeatability not measured. No release gate added. Detailed record: [`../stages_evidence.md`](../stages_evidence.md) Stage 5.
