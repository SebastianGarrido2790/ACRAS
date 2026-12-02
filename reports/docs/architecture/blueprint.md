# ACRAS Architecture & Engineering Blueprint

**Project:** ACRAS (Agentic Credit Risk & Analysis System)
**Author:** Sebastián Garrido Arévalo · **Date:** 2026-08-28 · **Status:** Pre-implementation architectural contract

> **What this document is.** The target architecture and engineering standards agreed *before* implementation: topology, boundaries, contracts, deployment shape, quality gates, and acceptance criteria. Everything here is a design commitment, not a claim about running code.
>
> **What this document is not.** It is not the implemented-state record. Actual build status, component-level reality, and the full Architectural Decision Record history live in [`system_design.md`](system_design.md). If this blueprint and the code disagree, `system_design.md` and the code win, and the conflict is surfaced — never silently reconciled.
>
> **Document roles.** `spec.md` = WHAT a feature must do · `plan.md` = HOW that feature is built · `tasks.md` = EXECUTION state · `blueprint.md` = the target architecture and standards · `system_design.md` = the ACTUAL SYSTEM plus ADR history.

---

## 1. System Architecture Overview

ACRAS is a three-tier decision-support system built on one non-negotiable boundary: **Tiers 1 and 2 are deterministic and version-pinned; Tier 3 is the only layer where non-deterministic LLM reasoning is permitted.**

- **Tier 1 — Frozen PD model.** A calibrated XGBoost model served behind FastAPI. Consumes validated raw financial features, returns a calibrated probability of default and a credit rating.
- **Tier 2 — Monte Carlo risk distribution.** Expands the scalar PD into P10/P50/P90 default-probability bands and deterministic financial ratios. Pure, vectorized, seeded, no network calls.
- **Tier 3 — Multi-agent interpretation.** A LangGraph fan-out to exactly three independently-mandated persona nodes (CRO, Growth, Capital), a deterministic convergence node, and a report builder. This is the only layer that calls an LLM.
- **LLM gateway.** Every LLM call routes through a provider-neutral gateway with per-provider circuit breakers and bounded primary→fallback routing.
- **Evidence bundle.** One typed, versioned Pydantic contract is the sole channel between tiers. No tier reads another's internal state; no LLM output ever becomes an input to a deterministic calculation.
- **Governance rails.** A Great Expectations data contract gates training; a dual calibration + discrimination gate blocks model promotion; a divergence gate blocks Tier 3 promotion. All decisions are logged as ADRs.

The architectural intent is *bounded authority*: the LLM layer is assumed untrustworthy, so the surrounding system confines its blast radius rather than trying to make the model trustworthy.

---

## 2. Architecture Decisions Before Implementation

These are the standing decisions the implementation must satisfy. Their full rationale and consequences are recorded as Accepted ADRs in `system_design.md` §6; this section is the pre-implementation contract, not a duplicate of the ADR log.

| Decision | Constraint it imposes | ADR |
| --- | --- | --- |
| Deterministic core / probabilistic shell | Tier 1–2 fully deterministic; no LLM output may feed a calculation | ADR-001 |
| Single evidence-bundle contract | One versioned contract is the only inter-tier channel | ADR-002, ADR-014, ADR-016, ADR-032 |
| Calibration is a release gate | Promotion requires calibration *and* discrimination | ADR-003, ADR-020, ADR-027 |
| Deterministic divergence | Divergence computed over structured `PersonaVerdict` fields, never LLM-judged prose | ADR-004 |
| Uniform low temperature | Divergence is engineered structurally, not sampled | ADR-005 |
| Gateway with breaker + fallback | All LLM calls go through one gateway; provider outage must not take down Tier 3 | ADR-006, ADR-009, ADR-034 |
| Data-contract gate before training | Failed expectations halt the pipeline | ADR-007, ADR-013 |
| Domain-native personas | Exactly three named mandates, not generic roles | ADR-008 |
| Training/serving separation | `pipelines/training/` trains; `tier1_ml/` only serves a frozen artifact | ADR-010, ADR-022 |
| Public dataset pin | Versioned, hash-pinned dataset with a stated SME proxy caveat | ADR-011, ADR-012 |
| Additive schema evolution | New optional fields may stay in a version; breaking changes require a new version | ADR-014, ADR-016 |

**Rules for new decisions.** An ADR is created only when all three gates pass: (1) the choice is hard to reverse, (2) a future reader would be surprised without the context, and (3) it was a real trade-off between viable alternatives. Decorative ADRs are not written. Accepted ADRs are never edited or deleted; a changed decision is recorded as a new dated ADR that explicitly supersedes the old one.

---

## 3. High-Level Architecture Diagram (Target)

```
                        ┌──────────────────────────────┐
                        │   Company profile input      │
                        │   (dashboard / API, Phase 6) │
                        └──────────────┬───────────────┘
                                       ▼
                    ┌────────────────────────────────────┐
                    │ TIER 1 — Frozen ML core (det.)     │
                    │ FastAPI · calibrated PD + rating   │
                    └────────────────┬───────────────────┘
                                     ▼
                    ┌────────────────────────────────────┐
                    │ TIER 2 — Monte Carlo (det.)        │
                    │ P10/P50/P90 + financial ratios     │
                    └────────────────┬───────────────────┘
                                     ▼
                    ┌────────────────────────────────────┐
                    │ EvidenceBundle (typed, versioned)  │
                    │ sole inter-tier channel            │
                    └────────────────┬───────────────────┘
                                     ▼
        ┌──────────────────────────────────────────────────────┐
        │ LLM GATEWAY — provider-neutral, breaker per provider │
        │ primary → fallback, bounded attempts, cost accounting│
        └───────────┬──────────────┬──────────────┬────────────┘
                    ▼              ▼              ▼
             ┌──────────┐   ┌────────────┐  ┌───────────┐
             │   CRO    │   │   Growth   │  │  Capital  │
             │ persona  │   │  persona   │  │  persona  │
             └────┬─────┘   └─────┬──────┘  └─────┬─────┘
                  └───────────────┼───────────────┘
                                  ▼
                 ┌─────────────────────────────────┐
                 │ Convergence (deterministic)     │
                 │ divergence + confidence + bounds│
                 └───────────────┬─────────────────┘
                                 ▼
                 ┌─────────────────────────────────┐
                 │ Report + machine-readable trace │
                 │ SUCCESS / ESCALATE (HITL)       │
                 └───────────────┬─────────────────┘
                                 ▼
                 ┌─────────────────────────────────┐
                 │ Dashboard (Risk Manager view)   │
                 └─────────────────────────────────┘

 Side systems: GX data contract → DVC training pipeline → promotion gate
               golden set + divergence gate → CI, blocks Tier 3 promotion
```

---

## 4. Component Descriptions (Planned Responsibilities)

| Component | Responsibility | Boundary |
| --- | --- | --- |
| Tier 1 FastAPI service | Serve the frozen, calibrated PD model and PD→rating mapping | Loads a lean artifact; zero training/registry runtime dependency |
| Feature contract | Single canonical feature list shared by training and serving | No duplicated hand-maintained feature list |
| Tier 2 Monte Carlo engine | Convert PD into P10/P50/P90 bands under seeded correlated shocks | Pure, vectorized, no network, no LLM input |
| Ratio extractor | Deterministic financial ratios with zero-division guards | Reads validated accounting profile; personas consume, never recompute |
| EvidenceBundle | Typed, immutable, versioned inter-tier payload | `extra="forbid"`, `frozen=True`; absence is `None`, never coerced |
| LLM Gateway | Provider-neutral completion interface with breaker + fallback | All LLM egress; no agent talks to a provider directly |
| Circuit breaker | Per-provider failure isolation and half-open probing | Process-local state; independent per provider |
| Persona workers | Exactly three read-only LLM nodes emitting `PersonaVerdict` | Isolated context; no tool calls; cannot see each other |
| Convergence node | Deterministic divergence, confidence proxy, bounds check, escalation decision | Pure function over structured verdicts |
| Orchestrator | LangGraph fan-out/fan-in, report assembly, trace construction | Bounded by step, token, time, and cost limits |
| Dashboard | Risk Manager input/output surface and escalation display | Presentation only; no decision authority |
| Evaluation harness | Golden set, calibration gate, divergence gate, regression checks | Blocks promotion; never auto-approves a loan |

---

## 5. Data Flow (Target)

1. A structured company profile (financials, loan terms, qualitative fields) enters via dashboard or API. Free-text scraping is out of scope.
2. The data contract validates the input shape; Tier 1 returns a calibrated PD and credit rating → bundle at **schema v0**.
3. Tier 2 expands the PD into P10/P50/P90 bands and attaches deterministic financial ratios → bundle at **schema v1**.
4. The completed bundle is validated and broadcast in parallel to the three persona nodes through the LLM gateway, each in an isolated context → bundle at **schema v2**.
5. Each persona emits one structured `PersonaVerdict` (`recommendation`, `lean`, `confidence`, `limitations`, `rationale`).
6. The convergence node computes a deterministic divergence score, a Tier 1 confidence proxy, and evaluates bounds. Outcome is **SUCCESS** or **ESCALATE** (divergence, low confidence, missing/invalid verdicts, gateway failure, bound breach, fallback use, unknown cost).
7. The orchestrator builds the executive report and a machine-readable trace (persona attempts, provider events, usage/cost, divergence inputs, bounds).
8. The dashboard displays the report and escalation state. A human makes the credit decision; the system never auto-approves.

---

## 6. API & Integration Contracts

**EvidenceBundle (inter-tier).** Immutable Pydantic model, `extra="forbid"`, `frozen=True`. Carries `company_id`, verified `raw_features`, optional Tier 1 outputs (`pd`, `credit_rating`), optional Tier 2 outputs (`pd_band`, `financial_ratios`), and optional Tier 3 fields (`covenant_flags`, `revenue_growth_rate`, `pipeline_value_estimate`, `concentration_flag`, `persona_verdicts`). `p90_pd` is derived from `pd_band.p90`. Version sequence: `pre-v0-draft` → `v0` → `v1` → `v2`.

**`PersonaVerdict` (Tier 3).** `persona ∈ {cro, growth, capital}`; `recommendation ∈ {approve, conditional, reject}` (canonical spelling is `"reject"`); `lean ∈ [-1, 1]`; `confidence ∈ [0, 1]`; `limitations: list[str]`; `rationale: str`. Enforced by schema-forced decoding, with a single bounded repair attempt as fallback.

**Tier 1 HTTP API.** `POST /predict` accepts a thin request (`company_id`, `raw_features`) validated against the canonical feature list; returns PD, rating, and model version. `GET /health` reports health plus model metadata, and returns `503 degraded` when the bundle cannot load. Malformed or non-canonical feature sets are rejected, not silently coerced.

**Gateway contract.** Provider-neutral request (messages, `correlation_id`, `max_tokens`, low temperature, `json_mode`) and normalized result (text, usage, provider/model, latency, finish reason, typed error category, cost or explicit unknown). No provider SDK leaks into agent code.

**Orchestration.** `run_tier3(bundle, gateway, config, correlation_id, rating_thresholds)` is the single Tier 3 entry point; it returns `Tier3Outcome` (status, reasons, report, trace, human-review flag). The gateway is injected, so Tier 3 is testable without network access.

**Configuration.** All tunables live in `params.yaml` behind typed, frozen Pydantic models (`Tier3Config`, `SimulationConfig`, `GatewayConfig`). Inline magic numbers at decision points are prohibited.

---

## 7. Deployment Architecture (Target)

- **Serving image.** Multi-stage Docker build on `python:3.12-slim`, dependencies resolved from `uv.lock`, runtime as a non-root user, lean serving dependencies only. No training group, no MLflow client, no secrets baked into the image.
- **Process model.** Tier 1 is a FastAPI/Uvicorn service. Tier 2 is in-process (no HTTP hop) to protect the sub-5 ms budget. Tier 3 is an in-process, bounded LangGraph orchestration; LLM egress is concentrated in the gateway.
- **Configuration and secrets.** Non-secret parameters in `params.yaml`; provider keys supplied by environment or an approved secret mechanism, never committed, logged, or placed in prompts.
- **CI/CD.** GitHub Actions runs lint, type-check, module-size ceiling, tests, and image build on push/PR. Full `dvc repro` in CI is deferred until the promotion gate is wired.
- **Environments.** Demo/development is the current target. Production multi-tenant auth, live core-banking integration, and a managed secrets store are explicitly out of scope for this iteration.
- **Rollback.** Tiers 1–2 are reverted by pinning the prior frozen artifact and configuration; Tier 3 by pinning the prior prompt/config version. Every report records the versions used.

---

## 8. Security & Governance Requirements

- **Untrusted by default.** User input, retrieved content, tool output, and model output are data, never authority. Role or prompt is not an access-control mechanism.
- **Bounded authority.** Personas are read-only: no tools, no evidence mutation, no visibility of other personas. The only privileged actions are deterministic and schema-validated.
- **Validator sandwich.** Input guardrail = evidence-bundle validation; stochastic step = persona LLM call; output guardrail = `PersonaVerdict` validation plus grounding check.
- **Secrets.** No credentials in source, logs, prompts, or artifacts. API keys are injected at runtime.
- **Bounded execution.** Every Tier 3 run enforces maximum gateway calls (6: three personas + one repair each), per-persona token cap, wall-clock bound, and a per-report cost cap. Unknown cost is *not* treated as zero — it is flagged and escalates.
- **Human decision boundary.** No loan is auto-approved; the system is decision-support only. Divergence, low confidence, invalid output, gateway failure, or bound breach routes to human review.
- **Governance gates.** Failed data contracts block training; failed calibration or discrimination blocks promotion; failed divergence checks block Tier 3 promotion. Invariants and their governing ADRs are canonical in `invariants.md`.

---

## 9. Observability, Reliability & Operational Targets

**Observability.** Each report emits a machine-readable trace: per-persona attempts, provider/model, latency, token usage, cost or explicit unknown, fallback events, finish reasons, typed error categories, divergence inputs and score, confidence proxy, bounds state, status, and escalation reasons.

**Reliability mechanisms.**
- Per-provider circuit breakers (closed/open/half-open) isolate a failing provider.
- At most one fallback attempt per call; no same-provider retry loops.
- One bounded repair attempt per persona on schema failure.
- Fail closed on unvalidated model output; incomplete reports escalate rather than finalize.

**Operational targets.**

| Target | Value |
| --- | --- |
| Full report wall-clock | < 15 min hard ceiling; < 2 min typical |
| Tier 1 + Tier 2 core latency | sub-5 ms P95 core engine (latency budget in `params.yaml`) |
| Per-report LLM cost | < $0.15 target; hard per-report cap enforced in config |
| Tier 3 gateway calls | ≤ 6 per report |
| Tier 3 tokens | ≤ 1,024 per persona |
| Reproducibility | Tiers 1–2 identical for same input + model version; Tier 3 fully versioned and logged |
| Auditability | Any report reconstructable from its trace without re-running the pipeline |

---

## 10. Testing & Engineering Quality

**Test layers.**
- *Unit:* deterministic functions, schemas, configuration, transformations, training/promotion, divergence, escalation, trace. Fast and network-free.
- *Integration:* component boundaries, data-contract gate, gateway resilience, container behavior.
- *Evaluation:* golden-set grounding and divergence checks; reserved for LLM behavior, not deterministic gates.
- *Benchmarks:* latency regression for Tier 2; excluded from routine instrumented runs when flaky.

**Mandatory techniques by risk.** Property-based tests for deterministic rules (divergence, confidence proxies, rating mapping); fuzzing for parsers and untrusted payloads; mutation testing periodically on formulas and thresholds; differential and metamorphic checks where outputs are hard to pin; adversarial review only for security/authorization boundaries, deterministic policy changes, schema migrations, irreversible operations, and stage gates.

**Quality gates.**
- `ruff` lint/format, `pyright` type check, module-size ceiling (1,000 lines), full `pytest` suite.
- Blocking coverage floor: 70% (`fail_under`); 70–80% on changed code is the review target, never a reason to weaken assertions.
- Tests are evidence of behavior; a green suite is necessary, not sufficient. Every acceptance criterion needs observable evidence, and skipped checks are reported honestly.

**Engineering standards.** Minimal safe change; reuse before new abstraction; no dependency without a stated requirement; typed contracts at every boundary; deterministic code for calculations and enforceable business rules; self-explanatory code with documentation reserved for domain language, rationale, constraints, and operations.

---

## 11. Blueprint Acceptance Criteria

The architecture is satisfied only when all of the following are demonstrated with evidence:

1. **Boundary integrity.** No LLM output reaches a Tier 1/Tier 2 calculation; verified by code structure and tests.
2. **Single channel.** All inter-tier data crosses through the versioned `EvidenceBundle`; no ad-hoc context paths exist.
3. **Contract enforcement.** Invalid bundles, verdicts, and requests are rejected at their boundaries, including malformed and adversarial payloads.
4. **Promotion gates.** Calibration, discrimination, and divergence gates each block promotion on failure, demonstrated in both directions.
5. **Resilience.** A simulated primary-provider outage completes without unhandled failure, via breaker and bounded fallback.
6. **Bounded execution.** Gateway calls, tokens, elapsed time, and cost stay within configured limits; breaches escalate.
7. **Deterministic reconciliation.** Divergence and escalation are reproducible functions over structured verdicts, unit-tested.
8. **Human boundary.** Divergence, low confidence, invalid output, unknown cost, or bound breach routes to human review; no auto-approval path exists.
9. **Auditability.** Every report has a trace sufficient to reconstruct inputs, versions, provider events, and the decision.
10. **Quality gates.** Lint, types, module size, tests, and coverage floor pass in CI on the integrated system.

---

## 12. Architectural Review — Decisions to Preserve Before Implementation

Before any implementation phase changes behavior in these areas, confirm the corresponding decision still holds; if it must change, log a superseding ADR rather than editing history.

- **Determinism boundary.** Tiers 1–2 stay deterministic and version-pinned; Tier 3 is the only stochastic layer.
- **Contract discipline.** The evidence bundle remains the sole inter-tier channel, immutable and versioned; additive optional fields are allowed, breaking changes need a new version.
- **Promotion discipline.** No model or Tier 3 layer reaches serving without passing its calibration/discrimination or divergence gate.
- **Bounded agency.** Personas stay read-only, isolated, tool-less, and single-shot; the convergence node stays deterministic.
- **Gateway monopoly.** All LLM egress goes through the gateway; no agent holds a provider client.
- **Budget ceilings.** Step, token, time, and cost bounds are enforced in code, not assumed.
- **Human authority.** The system recommends; a human decides. Escalation paths must remain reachable and observable.
- **No silent reconciliation.** Conflicts between blueprint, `system_design.md`, specs, ADRs, and invariants are surfaced for resolution.

---

## 13. Future Enhancements

Explicitly out of current scope, held here so they are not lost. These are not commitments:

- Loan-size-scaled divergence thresholds (deferred from MVP).
- Self-consistency majority voting across repeated persona calls (deferred from MVP).
- Long-term drift monitoring on persona voice across model or prompt updates.
- RAG-based ingestion of unstructured qualitative sources, if a future iteration moves beyond structured input.
- Portfolio-level aggregation across multiple reports, beyond the current single-file scope.
