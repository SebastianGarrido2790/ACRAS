# Phase 8 — Execution Plan: Governed Customization & User Preferences

**Status:** Approved 2026-12-23 (D8-01…D8-05) — Stage 0 ✅ Passed 2026-12-23; Stage A1 ✅ Passed 2026-12-24; Stage A2 ✅ Passed 2026-12-26; Stage A3 ✅ Passed 2026-12-27; Stage B1 ✅ Passed 2026-12-28; Stage B2 ✅ Passed 2026-12-28; Stage B3 ✅ Passed 2026-12-28; Stage B4 ✅ Passed 2026-12-29; Stage M2 ✅ Passed 2026-12-29; Stage C ✅ Passed 2026-12-29 with owner sign-off — Phase 8 closed 2026-12-29.

**Decisions:** D8-01 real-portfolio use ✅, D8-02 auditor transparency ✅ (see `implementation_plan.md`).

**Phase Implementation Plan:** [`implementation_plan.md`](implementation_plan.md)

Sequential stages. A stage starts only after the previous gate passes. Phase A (presentation) and Phase B (governed profiles) are strictly ordered: B builds on A’s preference plumbing but never depends on A’s features semantically.

---

## Stage 0 — Baseline Verification & Roadmap Enrollment

**Actions:**
1. Run full suite + Ruff/Pyright/module-size; record counts (baseline must be ≥659 passed / 90.24% from Phase 7 close, plus post-close UI commits).
2. Confirm anchors in `implementation_plan.md` §3 against current code; record any drift.
3. Add Phase 8 section to `implementation_roadmap.md` (planned, dependencies: Phase 7 complete).

**Gate:** baseline green and recorded in `stages_evidence.md` (to be created). ✅ Passed 2026-12-23 — 664 passed / 2 skipped / 90.16%; Ruff/Pyright/module-size clean; anchors confirmed, no material drift; Phase 8 enrolled in roadmap. Full evidence in [`stages_evidence.md`](stages_evidence.md).

---

## Phase A — Presentation Preferences (browser-local only)

### Stage A1 — Display Preferences

**Actions:**
1. Add a preferences panel (header menu) with: light/dark theme, font size (S/M/L), table density, PD/ratio formatting (percent vs decimal). Persist to `localStorage` under one versioned key (`acras.ui.prefs.v1`); apply via `data-*` attributes on `<html>`; no request ever carries these values.
2. Dark theme via CSS variables only (existing palette tokens); respect `prefers-reduced-motion` for transitions.
3. Falsification: with prefs set, API responses and audit records are byte-identical to defaults (test via TestClient + stored record hash).

**Gate:** prefs survive reload, never reach the backend (asserted), dashboard suites green. ✅ Passed 2026-12-24 — panel shipped in header with theme/font/density/number prefs persisted to `acras.ui.prefs.v1` (browser-local only, falsified by identical server renders); dark theme via CSS variables, reduced-motion respected; dashboard suites 57 passed. Full evidence in [`stages_evidence.md`](stages_evidence.md).

### Stage A2 — Report View Options & Record Export

**Actions:**
1. Report page: persona-lens filter (All / CRO / Growth / Capital) hiding non-selected persona articles; remember section expand/collapse defaults locally. Default view unchanged.
2. Read-only export endpoints: `GET /api/v1/runs/{run_id}/export.json` and `.csv` generated from the stored `AuditRecord` only (no recomputation); CSV = flattened summary fields (run, company, status, PD band, divergence, reasons, mode, profile stamp when present).
3. Update `UI_refresh.md` validation notes with new surface.

**Gate:** export bytes derive solely from stored records (tamper → same fail-closed errors); lens filter is DOM-only (report hash untouched). ✅ Passed 2026-12-26 — exports from stored record only (digest-verified reads), lens/expand browser-local; 58 dashboard tests passed. Full evidence in [`stages_evidence.md` § Stage A2](stages_evidence.md#stage-a2---report-view-options--record-export).

### Stage A3 — Saved Queue Views

**Actions:**
1. Queue: name-and-save current filter+sort to `localStorage`; list/apply/delete saved views; optional company-search text filter (read query over summaries).
2. Default queue behavior (needs-review filter) unchanged when no saved view is selected.

**Gate:** saved views are browser-local; queue API contract unchanged (additive sort/search params only if needed, backward-compatible defaults). ✅ Passed 2026-12-27 — saved views (status+q+sort) persist browser-locally under `acras.ui.queueViews.v1`; defaults unchanged; 59 dashboard tests passed. Full evidence in [`stages_evidence.md` § Stage A3](stages_evidence.md#stage-a3---saved-queue-views).

**Phase A gate:** all A stages pass; no audit-schema, payload, or logic diffs (`git diff` review); full suite green.

---

## Observability — Execution Monitoring (inserted between Phase A and B)

Added 2026-12-23 (D8-06/D8-07): observe the deterministic stages and the three personas without fabricating activity. The Data Scientist / Financial Analyst stages are deterministic functions (scoring, simulation), not chatty tool-using agents; the monitor shows truthful stage/attempt events only.

### Stage M1 — Post-Hoc Execution Replay

**Actions:**
1. Engine: expose scenario PD samples via a shared internal draw (`monte_carlo_scenario_pds`) with identical RNG sequence/numerics; existing band tests must pass unchanged (falsification: stored band reproduced exactly).
2. Trace page: “Recorded execution trace” — deterministic stages (scoring model/version, simulation config) + three parallel persona lanes built from stored attempt latencies (repair/fallback markers, provider/model per attempt), convergence outcome; explicit note that personas ran in parallel and lanes are durations, not a shared wall-clock origin (attempt start times are not recorded).
3. Monte Carlo distribution chart (trace + report + PDF): recomputed at read time from the stored PD and the manifest’s simulation-config snapshot (seed-pinned); histogram with P10/P50/P90 markers; recomputed percentiles cross-checked against the stored band and the match state displayed.
4. Report/PDF: same chart in the financial section, labeled “Distribution recomputed from stored PD + seed”.

**Falsification:** recomputed band ≠ stored band fails loudly in tests; monitoring on/off produces identical audit records (read-time only); offline-replay runs render the same replay (durations are scripted attempts, labeled as recorded).

**Gate:** chart + timeline visible on trace/report/PDF; numerics unchanged; full suite green. ✅ Passed 2026-12-24 (ahead of A1-A3 per owner direction; see stages_evidence.md).

### Stage M2 — Live SSE Streaming (after Phase B plumbing stabilizes)

**Actions:**
1. Background execution for live-gateway submissions with stage-boundary events only (scoring → simulation → persona started/finished per attempt incl. repair/fallback → convergence → persisted). No token streaming (personas are single-shot structured output); no event may influence outcomes.
2. SSE endpoint with reconnect by run id; UI “live” view swaps to the persisted report/trace on completion; offline replay stays synchronous (too fast to observe).
3. Falsification: identical request with streaming on vs off → byte-identical audit record; disconnect/reconnect mid-run loses no state; audit persistence remains the source of truth.

**Gate:** streaming proven outcome-neutral; latency to first event measured; rollback = disable flag, sync path unchanged. ✅ Passed 2026-12-29 — stage-boundary SSE with buffered reconnect replay; outcome-neutrality falsified (identical records modulo run id/timings); sync path unchanged. Full evidence in stages_evidence.md § Stage M2.

---

## Phase B — Governed Execution Profiles (real-portfolio controls)

### Stage B1 — Profile Registry & Configuration

**Actions:**
1. Draft ADR for named execution profiles + certified model allowlist (three-gate justification); owner acceptance recorded before B2 code.
2. Add typed registry to config (`params.yaml` + `loader.py`): threshold profiles `standard` (0.50, current default), `strict` (0.35), `lenient` (0.65) — values proposed, owner confirms at ADR acceptance; model presets: allowlist entries `{id, bundle_path, expected model_family/version, brier, auc}` seeded with the current promoted bundle only.
3. Startup validation (fail-closed): every registered bundle exists, loads, and its metrics match the registry entry exactly; any mismatch refuses startup (dashboard `/health` degraded with category, per existing pattern — never silent fallback to another model).

**Falsification:** tamper one registry metric → startup/health fails closed; register a nonexistent bundle → refused.

**Gate:** registry loads, defaults reproduce today’s behavior bit-for-bit, ADR accepted. ✅ Passed 2026-12-28 — typed registry in config (standard 0.50 == tier3 threshold, strict/lenient, one certified preset pinned to real bundle metrics); fail-closed startup validation wired to `/health` degradation; ADR-037 accepted. Full evidence in [`stages_evidence.md` § Stage B1](stages_evidence.md#stage-b1---profile-registry-startup-validation--adr).

### Stage B2 — Request & Audit Plumbing

**Actions:**
1. `AssessmentRequest`: additive optional fields `threshold_profile` / `model_preset` (Literal ids from registry, defaults `standard` / current promoted preset). Frozen/`extra=forbid` preserved; unknown ids → 422.
2. Orchestrator resolves an *effective copy* of config + scorer per run (threshold override; `InProcessTier1Scorer(bundle_path=…)` for the selected preset). App-default config object is never mutated (tested).
3. `VersionManifest`: additive profile stamp (profile id, preset id, effective threshold) with safe defaults so **pre-Phase-8 records still parse and reconstruct byte-identically**; `report_sha256` semantics unchanged.
4. Replay: non-default profile in `offline_replay` fails closed (exact-match inequality → existing 422 path); defaults replay unchanged.

**Falsification:** (a) legacy record fixture reconstructs identically; (b) same request twice with different profiles yields identical records except stamped fields; (c) shared config object unchanged after a profiled run; (d) tampered profiled record still raises `AuditIntegrityError`.

**Gate:** plumbing tests green incl. legacy reconstruction; no existing record changes hash. ✅ Passed 2026-12-28 — additive request/manifest fields with safe defaults, effective-config copy resolution, legacy records reconstruct identically; 99 focused tests passed. Full evidence in [`stages_evidence.md` § Stage B2](stages_evidence.md#stage-b2---request--audit-plumbing).

### Stage B3 — Operator UI (transparency-first)

**Actions:**
1. Assessment form: profile selectors (threshold profile, model preset) with consequence text per option (e.g. “Strict — more cases escalate to human review”; model preset shows family + Brier/AUC). Default selection shown as “Standard (default)”.
2. Non-default runs carry a persistent banner on form result, report page, trace page, and PDF: “Non-default profile: Strict / model X — recorded in audit trail” (D8-02). Governance disclosure gains additive effective-profile fields; API responses remain backward-compatible.
3. PDF report shows the effective profile + threshold in the convergence section.
4. Live mode only: selectors disabled with explanation in offline replay (values locked to standard).

**Gate:** UI tests cover default vs non-default rendering, banner presence, and disabled-in-replay state; accessibility (labels, focus) preserved. ✅ Passed 2026-12-28 — selectors live-only with consequence text, non-default banners on report/trace/PDF, defaults banner-free; B2 canonical-digest defect found and corrected (legacy records verify). Full evidence in [`stages_evidence.md` § Stage B3](stages_evidence.md#stage-b3---operator-ui-transparency-first--b2-canonical-digest-correction).

### Stage B4 — Falsification & Acceptance

**Actions:**
1. Differential test: identical evidence under Standard vs Strict → divergence identical, escalation differs exactly at the threshold boundary, both records truthful and reconstructible.
2. Negative tests: unknown profile id → 422; unpromoted/unregistered bundle → not selectable via UI or API; replay with non-default profile → 422; registry-metric tamper → startup refusal.
3. End-to-end browser check at desktop + split-pane widths; screenshots for evidence record.
4. Full suite + static checks; record counts/coverage.

**Gate:** all falsifications pass; full suite green; no default-profile behavior change (regression vs Phase 7 hashes). ✅ Passed 2026-12-29 — differential boundary, unknown-id 422s, unregistered-preset and profiled-replay rejections all falsified; 677 passed/8 skipped/89.64% (container 6/6 on fresh images). Full evidence in [`stages_evidence.md` § Stage B4](stages_evidence.md#stage-b4---falsification--acceptance).

---

## Stage C — Phase Validation & Sign-Off

**Actions:** final full-suite run; ADR consolidation check (B1 ADR accepted and indexed); PIR table in `implementation_plan.md`; `system_design.md` Phase 8 row; roadmap Phase 8 → Complete; runbook “Customization” section (what is local-only vs governed, how to read profile stamps); owner sign-off.

**Gate:** exit criteria evidenced, PIR has no unresolved High findings, owner sign-off recorded. ✅ Passed 2026-12-29 with owner sign-off — final run 686 passed/2 skipped/89.24%, static checks clean, ADR-037 consolidated, PIR complete, system_design/roadmap/runbook updated. **Owner sign-off recorded 2026-12-29.** Full evidence in stages_evidence.md § Stage C.

---

## Stage Index

| Stage | Name | Depends on | Gate |
| --- | --- | --- | --- |
| 0 | Baseline & enrollment | Phase 7 close | ✅ Passed 2026-12-23 |
| A1 | Display preferences | 0 | ✅ Passed 2026-12-24 |
| A2 | Report view options & export | A1 | ✅ Passed 2026-12-26 |
| A3 | Saved queue views | A1 | ✅ Passed 2026-12-27 |
| B1 | Profile registry, startup validation, ADR | A gate | ✅ Passed 2026-12-28 |
| B2 | Request/audit plumbing | B1 | ✅ Passed 2026-12-28 |
| B3 | Operator UI & transparency banners | B2 | ✅ Passed 2026-12-28 |
| B4 | Falsification & acceptance | B3 | ✅ Passed 2026-12-29 |
| M1 | Post-hoc execution replay (trace timeline + Monte Carlo chart) | 0 (ahead of A per owner direction) | ✅ Passed 2026-12-24 |
| M2 | Live SSE streaming (stage-boundary events) | B4 | ✅ Passed 2026-12-29 |
| C | Validation, PIR & sign-off | M2 | ✅ Passed 2026-12-29 (owner sign-off recorded) |

## Global controls

- Stop-the-line on any unexpected failure; preserve evidence before fixing.
- Presentation prefs (Phase A) must never reach the backend — asserted in tests, not just by convention.
- Any change to default behavior (Standard profile ≠ today’s hashes) is a stop-and-escalate event.
- No secrets in config, UI, or audit records; profile registry contains paths/ids/metrics only.
- Every governed-profile run must answer, from its audit record alone: *which profile, which model, which threshold, and would Standard have decided differently?*
