# Implementation Roadmap — ACRAS (Agentic Credit Risk & Analysis System)

**Author:** Sebastián Garrido Arévalo · **Date:** 2026-08-28 (rechartered 2026-10-09) · **Status:** Phases 0–9 complete

---

## Document Overview

- **What it is:** A non-authoritative, high-level sequencing file: major capabilities, dependency order, and evidence-based phase exit criteria from Phase 0 through Phase 7.
- **Why it exists:** Expresses what gets built, in what dependency order, and what evidence unlocks the next stage — nothing more.
- **How to use it:** Read for sequencing and exit gates only. For decisions, see phase implementation plans (`reports/docs/phases/`); for architecture and the ADR ledger, see `reports/docs/architecture/system_design.md`; for feature behavior, see specifications; for procedure, see skills and workflows.

> This file is deliberately non-authoritative. It MUST NOT contain detailed technical specifications, file-by-file instructions, algorithms, individual requirements, task lists, technical decisions, agent prompts, or detailed architecture. Those belong in phase plans, ADRs, specifications, and code. If this file and an authoritative artifact disagree, the authoritative artifact wins — surface the conflict rather than editing this file to overrule it.

It answers: *what major capabilities do we expect to build, in what dependency order, and what evidence unlocks the next stage?*

---

## Phase 0 — Scaffolding & Data Contracts ✅ **Complete** (closed 2026-09-21)

**Goal:** Stand up the repo, tracking infrastructure, and the data-contract gate before any modeling begins.

**Capabilities:**
- repository structure and CI baseline
- DVC-tracked dataset with isolated remote
- Great Expectations data-contract gate
- pre-v0 evidence-bundle contract

**Exit criteria:**
- deliberately corrupted data sample demonstrably halted by the GX gate before training.

**Dependencies:** none.

---

## Phase 1 — Tier 1 Frozen ML Core ✅ **Complete** (closed 2026-10-02)

**Goal:** Train, validate, and serve a calibrated PD model — the deterministic foundation every other tier depends on.

**Capabilities:**
- calibrated PD model (discrimination + calibration gates)
- frozen, versioned model artifact
- FastAPI serving layer aligned to the evidence-bundle contract

**Exit criteria:**
- deliberately miscalibrated candidate demonstrably blocked at promotion despite strong AUC;
- live endpoint returns a PD for a sample request.

**Dependencies:** Phase 0.

---

## Phase 2 — Tier 2 Monte Carlo Risk Distribution ✅ **Complete** (closed 2026-10-08)

**Goal:** Replace the point PD with a defensible risk distribution.

**Capabilities:**
- vectorized Monte Carlo engine (N ≥ 10,000)
- closed-form analytical benchmark and tolerance gate
- evidence-bundle schema v1 (P10/P50/P90)
- sub-5ms latency benchmark

**Exit criteria:**
- simulation output matches the analytical benchmark within defined tolerance;
- runtime stays in the sub-5ms budget at N=10,000.

**Dependencies:** Phase 1.

---

## Phase 3 — LLM Gateway & Provider Resilience ✅ **Complete** (closed 2026-10-19)

**Goal:** Build the resilience infrastructure Tier 3 will depend on *before* Tier 3 exists.

**Capabilities:**
- provider-abstracted LLM gateway
- circuit breaker with defined failure thresholds
- fallback observability and cost logging

**Exit criteria:**
- forced primary-provider failure results in automatic fallback with no unhandled exception, logged and observable.

**Exit evidence:** 110 deterministic mock-transport tests plus a green 191-test suite, Ruff and Pyright clean. Primary `gemini-2.5-flash` (15 s) with Groq-direct `openai/gpt-oss-20b` fallback (20 s) over one injectable `httpx` transport; bounded routing (one primary + at most one fallback, zero same-provider retries); typed dual-provider failure; independent per-provider `pybreaker` breakers (3 failures / 30 s / 1 probe); versioned redacted provider events with usage/cost-known semantics. Deterministic Tier 1–2 and EvidenceBundle v1 unchanged; ADR-034 (fallback designation) consolidated in `system_design.md` §3. Evidence: `reports/docs/phases/phase_3/` (execution plan stages 0–9, PIR, exit-criteria audit). Human Phase 3 sign-off recorded 2026-10-19.

**Dependencies:** none technically; sequenced here because Phase 4 needs it in place.

---

## Phase 4 — Tier 3 Multi-Agent Persona Layer ✅ **Complete** (closed 2026-12-02)

**Status:** Complete; closed 2026-12-02 after evidence review and owner sign-off.

**Goal:** Build the persona nodes and the deterministic convergence node — the structural heart of the system.

**Delivered capabilities:**
- persona agents with rubric-conditioned interpretation
- structured verdict contract
- deterministic divergence scoring and HITL escalation
- bounded LangGraph orchestration, deterministic executive report, and in-memory trace

**Exit criteria:**
- happy path produces a coherent report;
- engineered divergence yields distinct persona verdicts and HITL escalation;
- injected persona failure produces `incomplete` with no report;
- invariant and offline harness tests cover `success`, `escalate`, and `incomplete`.

**Evidence:** Phase 4 Stage 5 full suite: 399 passed / 5 skipped, 87.74% coverage; Ruff, Pyright, module-size check, independent falsification, and serving-image build passed. See `reports/docs/phases/phase_4/stages_evidence.md`.

**Limitations:** Five synthetic fixtures evidence behavior, not calibration or population performance. Tier 1 confidence/divergence thresholds remain provisional; trace persistence and Tier 3 promotion remain Phase 5/6 work. Gate R-B prerequisites still block the raw-row demo and Phase 5 promotion.

**Dependencies:** Phase 1 (evidence data), Phase 2 (P10/P50/P90 fields), Phase 3 (gateway).

---

## Phase 5 — Evaluation Harness & Governance Gates ✅ **Complete** (closed 2026-12-09)

**Status:** Closed 2026-12-09 with owner sign-off. Exit criteria met: deliberately miscalibrated Tier 1 and non-divergent Tier 3 controls are both demonstrably blocked. Gate 4 (Tier 3 candidate promotion) was closed not passed; no promotion-ready candidate is claimed.

**Goal:** Turn designed calibration and divergence rules into automated, enforced checks.

**Possible capabilities:**
- versioned golden dataset
- automated calibration gate
- automated divergence gate
- grounding and regression checks wired into CI

**Exit criteria:**
- deliberately miscalibrated model *and* deliberately non-divergent Tier 3 configuration both demonstrably blocked by CI.

**Dependencies:** Phase 1 (model to gate), Phase 4 (Tier 3 to gate).

---

## Phase 6 — Dashboard & Audit Layer ✅ **Complete** (closed 2026-12-14)

**Goal:** Usable Risk Manager interface with every report fully auditable after the fact.

**Possible capabilities:**
- report input/view interface
- machine-readable trace persistence
- escalation-state surfacing

**Exit criteria:**
- completed report fully reconstructible from stored trace logs alone, without re-running the pipeline.

**Dependencies:** Phase 4, Phase 5.

---

## Phase 7 — Integration & Documentation Close-Out ✅ **Complete** (closed 2026-12-19)

**Goal:** Consolidate all tiers against acceptance scenarios and close out the documentation set.

**Possible capabilities:**
- end-to-end acceptance validation
- as-built architecture record
- finalized runbook and published repo

**Exit criteria:**
- every item in the Charter's Definition of Done satisfied.

**Close-out summary:** Both acceptance presets validated end-to-end via offline replay (byte-identical reconstruction, tamper fail-closed, AC-1–AC-10 evidenced; standalone CLI replay defect disclosed/deferred). Documentation reconciled (README, roadmap, challenge guide, blueprint confirmed) and operations runbook created. Repository hygiene done (`main.py` placeholder documented, Compose Tier 1 wired) and `main` branch protection activated (D7-02). Dashboard containerized via `Dockerfile.dashboard` + Compose (D7-03; Tier 1 image unchanged). Final validation: 659 passed, 2 skipped, 90.24%; PIR complete with no High-severity findings; no new ADRs qualified (ledger ADR-001–ADR-036). Residuals carried: Gate 4 not passed, D6-05a live pacing unmeasured, DVC clean-clone unverified.

**Dependencies:** all prior phases.

---

## Phase 8 — Governed Customization & User Preferences ✅ **Complete** (closed 2026-12-29)

**Goal:** Let users tailor how the application is used — presentation preferences freely, execution-relevant choices only through governed, audited profiles.

**Possible capabilities:**
- Phase A: display preferences (theme, font, density, number format), report view options (persona lens, expand defaults), saved queue views, read-only record export (JSON/CSV) — all browser-local, zero audit impact.
- Phase B: named threshold profiles (Standard/Strict/Lenient) and certified promoted-model presets, stamped into every audit record with non-default banners (real-portfolio use, auditor transparency — D8-01/D8-02).

**Exit criteria:**
- Phase A preferences demonstrably never reach the backend; Phase B runs are reproducible from their audit records alone (profile/model/threshold stamped); unpromoted models unselectable; legacy records still reconstruct byte-identically.

**Dependencies:** Phase 7 complete.

---

## Phase 9 — PD Epsilon Floor ✅ **Complete** (closed 2027-01-02)

**Goal:** Safest-end companies (model PD exactly 0.0/1.0) get truthful micro-spread simulation bands instead of degenerate all-zero/all-one collapses.

**Possible capabilities:**
- simulation-input epsilon floor ε=1e-4 with symmetric ceiling, pinned per-record (ADR-038)
- trace disclosure of floor + scored-PD semantics; legacy charts preserved

**Exit criteria:**
- non-degenerate numerics bit-identical (PD 0.032 pin); legacy records verify and render as recorded; full suite green.

**Close-out summary:** Floor shipped in the shared scenario draw (Tier 1 scored PD untouched); canonical-digest exclusion preserves pre-Phase-9 records; trace chart recomputes legacy draws floor-disabled. Final validation: 690 passed, 2 skipped, 89.26%; PIR complete (one canonical defect found and corrected in Stage 3, one legacy test updated in Stage 4). Residuals carried as in Phase 8.

**Close-out summary:** Phase A shipped browser-local display preferences (theme/font/density/number format), persona lens + expand defaults, saved queue views, and JSON/CSV record export — all falsified as never reaching the backend. Phase B shipped governed execution profiles (ADR-037): named threshold profiles (Standard 0.50 default / Strict 0.35 / Lenient 0.65) and a certified promoted-model allowlist with fail-closed startup validation, additive audit stamping, and non-default transparency banners on report/trace/PDF. Observability (M1/M2): post-hoc recorded-execution replay with recomputed Monte Carlo distribution chart (trace-only) and live SSE streaming proven outcome-neutral. Final validation: 686 passed, 2 skipped, 89.24%; PIR complete (three in-phase defects found and corrected: canonical digests, profiled replay, unknown-profile 500). Residuals carried: Gate 4 not passed, D6-05a unmeasured, DVC clean-clone unverified, dark-theme contrast polish pending.

---

## Dependency Order & De-Scope Lever

Phase 0 → 1 → 2 → 3 → 4 → 5 → 6 → 7 is a strictly linear dependency chain: each tier consumes the previous tier's real output rather than a mock, so no phase runs meaningfully in parallel with another. Phases 8–9 extend this chain with presentation/governance customization and simulation-floor refinements only; neither introduces a new tier.

Explicit de-scope lever, decided now rather than under deadline pressure: if the schedule runs long, cut **Phase 6 interface polish first** (degradable to a CLI or notebook-driven path) — never eval rigor (Phase 5) or acceptance criteria (Phase 7).
