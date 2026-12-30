# Phase 8 — Implementation Plan: Governed Customization & User Preferences

**Status:** Approved 2026-12-23 — D8-01…D8-05 all owner-approved. Implementation authorized to begin at Stage 0.
**Predecessor:** Phase 7 (closed 2026-12-19, owner sign-off).

## 1. Decisions

| ID | Decision | Status |
| --- | --- | --- |
| D8-01 | Phase B controls are for **real portfolio use**, not demo-only flexibility. Guardrails are therefore production-grade: allowlists, audit stamping, fail-closed validation. | ✅ Owner-decided 2026-12-23 |
| D8-02 | **Auditor transparency by default:** any non-default execution profile is visible on the submission form, the report page, the trace page, and inside the audit record. No silent customization. | ✅ Owner-decided 2026-12-23 |
| D8-03 | Thresholds are exposed only as **named profiles** (e.g. Standard/Strict/Lenient), never as free numeric inputs. | ✅ Owner-approved 2026-12-23 (with plan approval) |
| D8-04 | Model selection is an **allowlist of promoted bundles only** (startup-validated against their manifest metrics), never a path/URL picker. | ✅ Owner-approved 2026-12-23 (with plan approval) |
| D8-05 | Presentation preferences (Phase A) are **browser-local only** (`localStorage`); they are never sent to, or recorded by, the backend. | ✅ Owner-approved 2026-12-23 (with plan approval) |
| D8-06 | Observability is delivered in **two phases**: post-hoc execution replay first (recorded trace + recomputed Monte Carlo distribution), then true live SSE streaming. Monitoring must never alter outcomes or audit records, and must be labeled truthfully (no synthetic agent logs). | ✅ Owner-decided 2026-12-23 |
| D8-07 | The Monte Carlo distribution chart appears on the **trace page only** (amended 2026-12-24: removed from report page/PDF per owner direction — decision-support views stay clean; chart geometry redesigned with plot inset and degenerate point-mass rendering). | ✅ Owner-decided 2026-12-23, amended 2026-12-24 |

## 2. Scope

**In scope**

- Phase A: theme (light/dark), font size, table density, number formatting (percent vs decimal), report section expand/collapse defaults, persona-lens filter (CRO/Growth/Capital) on the report page, saved queue views (named filter+sort, browser-local), read-only record export (JSON/CSV download from the stored audit record).
- Phase B: typed execution-profile registry in configuration; per-run profile selection (threshold profile + certified model preset); additive audit stamping of the effective profile; UI controls with consequence text and non-default banners; falsification tests.

**Out of scope**

- Editing safety bounds (cost cap, time/call/token limits), prompts, rating thresholds, or calibration parameters from any UI.
- Per-user server-side preference storage, accounts/RBAC, multi-tenancy.
- Any change to divergence *mechanism* (ADR-004), persona rubrics (ADR-005/008), or promotion gates (INV-3).
- Custom profiles in offline replay (replay remains exact-preset fail-closed).

## 3. Current-state anchors (verified 2026-12-23)

| Anchor | Location | Relevance |
| --- | --- | --- |
| Divergence threshold source | `params.yaml` `tier3.divergence_threshold: 0.50` → `src/config/loader.py` `Tier3Config` | Profile overrides must resolve through config, never ad-hoc request floats. |
| Threshold flow into verdicts | `src/assessment/orchestrator.py`, `src/agents/orchestration/graph.py` (`EscalationInputs`) | Single injection point per run; profile resolution belongs at the orchestrator boundary. |
| Audit stamp (already present) | `VersionManifest.tier3.divergence_threshold`, `Tier1VersionInfo` (model family/version/Brier/AUC/CV Brier) in `src/assessment/models.py` | Effective threshold is already recorded; Phase B adds profile *identity* additively (defaulted field) so pre-Phase-8 records still reconstruct. |
| Model serving pin | `DEFAULT_BUNDLE_PATH = artifacts/promoted_model_bundle.joblib` (`src/tier1_ml/service.py`), injected via `InProcessTier1Scorer(bundle_path=…)` | Preset = allowlisted bundle path + expected manifest metrics, validated at startup; scorer selection is constructor injection, not a global swap. |
| Replay exactness | `ReplayLibrary.preset_id_for` compares `build_request(profile, OFFLINE_REPLAY) == request` (`src/dashboard/replay.py`) | A defaulted profile field keeps replay equality; any non-default profile in replay fails closed with 422 — desired behavior, must be tested. |
| Request strictness | `AssessmentRequest` is frozen, `extra="forbid"` (`src/assessment/models.py`) | Adding optional profile fields is the only sanctioned extension path. |
| Governance surface | `src/dashboard/governance.py` (`GovernanceDisclosure`, mode badges), footer simplified in Phase 7 follow-ups | Phase B adds effective-profile disclosure reusing this channel; API payloads gain additive fields only. |

## 4. Governing invariants & risks

- **INV-1 / INV-3:** a selectable model that has not passed discrimination **and** calibration gates would void the promotion guarantee. Mitigation: startup validation refuses any preset whose bundle metrics disagree with its registry entry; unpromoted bundles are not registrable.
- **INV-2 / INV-4:** profile selection must flow through the typed request → orchestrator → manifest path; no UI-only state may influence escalation.
- **INV-10:** non-default profiles display a persistent banner (“Non-default profile: Strict — escalates more cases to human review”); nothing may read as approval.
- **Reproducibility:** records written before Phase 8 must still reconstruct byte-identically (additive defaulted fields only; falsified in Stage B2).
- **Shared-config leakage:** per-run effective config must be a copy; the app-default `AppConfig` must never be mutated by a request (tested in B2).

## 5. ADR expectation

Phase B introduces a durable governance concept (named execution profiles + certified model allowlist) with real trade-offs — expected to pass the three-gate ADR test (hard to reverse once auditors rely on profile identity; surprising without context; genuine alternatives: free sliders vs named profiles). Stage B1 includes drafting the ADR for owner acceptance; Phase A does not qualify.

**Outcome:** ADR-037 accepted 2026-12-23 (B1). No other Phase 8 decision qualifies for an ADR (Phase A/M items are presentation/observability choices, cheap to reverse).

## 6. Post-Implementation Review (Stage C, 2026-12-29)

| Item | Expectation | Actual | Finding | Severity | Remediation | Status |
| --- | --- | --- | --- | --- | --- | --- |
| Phase A (A1–A3) | Browser-local prefs; zero audit impact | Shipped; falsified (identical server renders, no prefs channel) | Dark-theme contrast defects observed in A2 screenshots (headings/guide/tips) | Low |Polish commit recommended post-close; not blocking (light theme default unaffected) | Accepted — polish deferred |
| Phase B registry (B1) | Named profiles + certified allowlist, fail-closed startup | Shipped; ADR-037 accepted; `/health` degrades on mismatch | None | — | — | Complete |
| B2 canonical digests | Legacy records reconstruct identically | **Defect found in B3:** default stamps changed canonical bytes → all pre-Phase-8 records failed verification (home 422) | High (caught pre-release by B3 live check) | Fixed in B3: canonical form excludes default stamps; legacy regression test added; all local records re-verify | Complete (corrected) |
| B2/B4 replay guard | Profiled replay fails closed | **Gap found in B4:** replay initially ignored profile selection (silent threshold use) | Medium | Fixed in B4: `ReplayLibrary.preset_id_for` rejects any profile selection; 422 fail-closed tested | Complete (corrected) |
| API unknown-profile handling | 422, never 500 | **Gap found in B4** for injected runners (orchestrator ValueError unhandled) | Medium | Fixed in B4: mapped to 422 `unknown_execution_profile` | Complete (corrected) |
| M1 replay | Truthful trace + recomputed distribution | Shipped; band equivalence falsified; placement amended to trace-only (D8-07) | None | — | Complete |
| M2 streaming | Outcome-neutral SSE | Shipped; neutrality falsified (identical records modulo id/timings) | Live submit with real keys not exercised in this environment (no provider keys) | Low | Exercise when keys available; wiring covered by scripted-gateway tests | Accepted residual |
| Coverage trend | ≥70% floor | 89.24% final (686 passed) — down from 90.16% baseline as new surface (profiles/exports/live) added faster than tests | Low | Floor respected with margin; new-code coverage targeted in future stages | Accepted |
| Carried residuals | Gate 4, D6-05a, DVC, CLI replay defect | Unchanged, explicitly out of Phase 8 scope | Medium (pre-existing) | Tracked post-phase as before | Accepted residuals |

## 7. Phase Closure Checklist

| Condition | State |
| --- | --- |
| All approval-required decisions have a final status | ✅ Verified — D8-01…D8-07 recorded |
| Implementation stages have passed their gates | ✅ Verified — Stages 0, A1–A3, B1–B4, M1, M2 all passed (2026-12-23…2026-12-29) |
| Required tests and evaluations provide evidence | ✅ Verified — final run 686 passed / 2 skipped / 89.24% |
| Material deviations resolved or explicitly accepted | ✅ Verified — PIR above; three defects found and corrected in-phase; residuals accepted |
| Required ADRs consolidated (if any new ones qualify) | ✅ Verified — ADR-037 accepted; ledger ADR-001–ADR-037 |
| Post-Implementation Review complete | ✅ Verified — §6 above |
| Phase exit criteria independently verified | ✅ Verified — Stage C final validation (this section) |
| Owner sign-off | ✅ Verified — owner signed off Phase 8 close-out 2026-12-29 |
