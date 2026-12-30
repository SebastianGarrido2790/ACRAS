# Phase 8 — Stage Evidence

**Phase:** 8 — Governed Customization & User Preferences
**Status:** Stage 0 passed 2026-12-23; M1 passed 2026-12-24; A1 passed 2026-12-24; A2 passed 2026-12-26; A3 passed 2026-12-27; B1 passed 2026-12-28; B2 passed 2026-12-28; B3 passed 2026-12-28; B4 passed 2026-12-29; M2 passed 2026-12-29; C passed 2026-12-29 with owner sign-off — Phase 8 closed.
**Authority:** `execution_plan.md` controls the stage sequence and gates; this file records observed stage evidence and outcomes.

---

## Stage Index

| Stage | Name | Status | Evidence |
| --- | --- | --- | --- |
| 0 | Baseline Verification & Roadmap Enrollment | ✅ Passed — 2026-12-23 | This record |
| A1 | Display Preferences | ✅ Passed - 2026-12-24 | This record |
| A2 | Report View Options & Export | ✅ Passed - 2026-12-26 | This record |
| A3 | Saved Queue Views | Passed - 2026-12-27 | This record |
| B1 | Profile Registry, Startup Validation & ADR | Passed - 2026-12-28 | This record |
| B2 | Request & Audit Plumbing | Passed - 2026-12-28 | This record |
| B3 | Operator UI & Transparency Banners | Passed - 2026-12-28 | This record |
| B4 | Falsification & Acceptance | Passed - 2026-12-29 | This record |
| C | Phase Validation & Sign-Off | Passed - 2026-12-29 (owner sign-off recorded) | This record |
| M1 | Post-hoc execution replay (trace timeline + Monte Carlo chart) | Passed - 2026-12-24 (ahead of A1-A3 per owner direction) | This record |
| M2 | Live SSE streaming (stage-boundary events) | Passed - 2026-12-29 | This record |

---

## Stage 0 — Baseline Verification & Roadmap Enrollment

**Date:** 2026-12-23
**Baseline commit:** `cab3496` (Phase 8 plan approval; working tree clean before edits).

### Verification results (observed)

| Check | Result |
| --- | --- |
| `docker build -t acras-tier1:stage7 .` / `docker build -f Dockerfile.dashboard -t acras-dashboard:stage7 .` | Both built (current source) |
| `uv run pytest -q --cov=src --cov-report=term` | **`664 passed, 2 skipped, 90.16%`** (185.20 s) — Phase 7 final 659 + post-close UI/report tests (report analysis + PDF view); coverage floor 70% met |
| `uv run ruff check .` | All checks passed |
| `uv run pyright` | 0 errors, 0 warnings, 0 informations |
| `uv run python scripts/check_module_size.py` | PASS — all files under 1,000 lines |

### Anchor drift check (`implementation_plan.md` §3)

| Anchor | Result |
| --- | --- |
| `params.yaml` `tier3.divergence_threshold: 0.50` | Confirmed (line 107) |
| `Tier1VersionInfo` / `Tier3VersionInfo` / `VersionManifest` in `src/assessment/models.py` | Confirmed (lines 260 / 296 / 313); effective threshold already stamped in Tier3VersionInfo |
| `DEFAULT_BUNDLE_PATH` in `src/tier1_ml/service.py` | Confirmed (`artifacts/promoted_model_bundle.joblib`) |
| `ReplayLibrary.preset_id_for` exact-match in `src/dashboard/replay.py` | Confirmed (line 198) |
| Drift | None material; anchors accurate as planned |

### Roadmap enrollment

`reports/docs/implementation_roadmap.md`: Phase 8 section added (**Planned**, approved 2026-12-23) with Phase A/B capabilities and exit criteria; header status → “Phases 0–7 complete; Phase 8 planned”; dependency note updated (Phase 8 adds no new tier).

### Gate

✅ **Passed 2026-12-23.** Baseline green (664 passed / 2 skipped / 90.16%; Ruff/Pyright/module-size clean), anchors confirmed without material drift, Phase 8 enrolled in the roadmap. Stage A1 authorized per execution plan.

---

## Stage M1 - Post-Hoc Execution Replay (implemented ahead of A1-A3 per owner direction 2026-12-24)

**Baseline:** Phase 8 Stage 0 at commit `39e420e` plus already-pushed UI/report work through `2f83e7b`.

### Changes

| Area | Change | Evidence |
| --- | --- | --- |
| `src/tier2_simulation/engine.py` | Extracted `_scenario_pds` shared draw; added public `monte_carlo_scenario_pds`. Band computation unchanged. | Manual equivalence check PD 0.0/0.032/0.25/1.0: recomputed percentiles == band exactly; simulation + sensitivity + perf tests pass (20) |
| `src/dashboard/report_analysis.py` | `distribution_histogram` bins scenario PDs (degenerate single low bar at 35% height). | Unit tests incl. degenerate case |
| `src/dashboard/views.py` | `_distribution_context` recomputes from stored PD + manifest simulation snapshot; cross-checks recomputed band vs stored (`band_matches`). `_timeline_context` builds parallel persona lanes from recorded attempt latencies. | View tests assert match note on trace page |
| Templates | `_distribution.html` SVG chart macro used on trace, report detail, and PDF print page. Trace gains "Recorded execution trace" lanes + attempt list (provider/model/ms/repair/fallback) with explicit no-wall-clock-origin label. | Live browser: trace lanes (CRO/Growth/Capital), chart on report + PDF, match note true |
| Docs | Execution plan M1/M2 inserted (D8-06/D8-07); M2 (live SSE) scheduled after B4. | This record |

### Gate

Passed 2026-12-24. Numerics unchanged (band equivalence falsified in tests); monitoring is read-time only (audit records untouched); dashboard/simulation tests green (59 combined in focused runs across views/analysis/app/api/security/replay/simulation suites during development; final counts in commit message). A1-A3 remain pending; M2 not started.

---

## Stage A1 - Display Preferences

**Date:** 2026-12-24
**Baseline:** M1 commits through `0e9f694` plus post-M1 UI follow-ups (trace-only chart, plain-language explanations).

### Changes

| Area | Change |
| --- | --- |
| `templates/base.html` | Header Display button + preferences panel (theme, font size, table density, numbers); asset versions bumped |
| `static/app.js` | `acras.ui.prefs.v1` localStorage load/apply/save via `data-*` on `<html>`; panel toggle with viewport clamp; client-side PD/ratio number formatting (decimal vs percent, band triples) |
| `static/styles.css` | Dark theme CSS variables, font-size scales, compact density, prefs panel styles, `prefers-reduced-motion` |
| `templates/run_detail.html` | `data-decimal(s)` hooks on PD, PD band, ratio values for client-side formatting |
| Tests | `test_display_preferences_are_browser_local`: panel/key shipped statically; server render identical across requests (no prefs channel to backend) |

### Verification (observed)

- Dashboard suites: **57 passed** (views/app/api/security/replay incl. new A1 falsification test); Ruff clean; Pyright 0 errors.
- Browser (rebuilt via launcher): set Dark/Large/Compact/Percentages -> `localStorage` contains `acras.ui.prefs.v1` JSON; `data-theme=dark` (body bg rgb(13,26,33)), root font 18.5px; report PD renders `0.64%`, band `0.08% / 0.35% / 1.29%`; prefs survive navigation; panel clamped fully in viewport (left 8px) when header wraps.
- Falsification: prefs exist only in browser JS/localStorage; no request carries them (API/audit paths untouched - git diff limited to templates/static/tests).

### Gate

Passed 2026-12-24. Preferences survive reload, never reach the backend, dashboard suites green. Stage A2 authorized per execution plan.

---

## Stage A2 - Report View Options & Record Export

**Date:** 2026-12-26
**Baseline:** Stage A1 at commit `f4104e3` plus post-A1 UI follow-ups pushed through `062b3e4`.

### Changes

| Area | Change |
| --- | --- |
| `src/dashboard/exports.py` (new) | `record_to_json` (canonical sorted compact serialization of stored record) and `record_to_csv` (flattened single-row summary: run/company/rating/PD band/status/divergence/reasons/mode/badge/sha). Derived solely from stored `AuditRecord`; reads go through digest-verifying `AuditStore.get`, reconstruction still fail-closed. |
| `src/dashboard/api.py` | `GET /api/v1/runs/{run_id}/export.json` and `/export.csv` download routes (attachment disposition); unknown run -> existing 404 handler. |
| `templates/run_detail.html` | Persona-lens controls (All/CRO/Growth/Capital), `data-persona` on persona articles, expand-sections-by-default checkbox above the deterministic report preview. |
| `static/app.js` | `wireReportView`: lens filter (DOM-only), persisted in prefs (`lens`, `expandSections`); raw-Markdown details open follows the toggle. |
| `static/styles.css` | Lens button styles (active pill), hidden persona articles. |
| Tests | Export JSON/CSV content + headers + 404; lens/expand markup assertions. |

### Verification (observed)

- Dashboard suites: **58 passed** (views/app/api/security/replay incl. export test); Ruff clean; Pyright 0 errors.
- Live (rebuilt via launcher): CSV row for run `ab0e63b1...` carries rating AAA, band, divergence 0.0165, sha a8fa1e71...; export.json HTTP 200.
- Browser lens test: CRO lens hides Growth+Capital (visible CRO only), All restores all three; expand toggle opens/closes raw Markdown details and persists to localStorage. Report hash untouched (DOM-only filtering).

### Out-of-scope observations (not fixed in A2)

- Dark theme (A1) has contrast defects visible in screenshots: `h1` company name and `.read-guide` heading render near-invisible (dark text on dark surface), and `.tip` dotted terms in guide text are low-contrast. Recommend a small A1 polish commit (explicit dark-mode overrides for headings/guide/tip) before Phase B UI work depends on it.

### Gate

Passed 2026-12-26. Exports derive solely from stored records; lens is DOM-only; suites green. Stage A3 authorized per execution plan.

---

## Stage A3 - Saved Queue Views

**Date:** 2026-12-27
**Baseline:** Stage A2 at commit `79c11e9` plus gate-link fix `22006a5`.

### Changes

| Area | Change |
| --- | --- |
| `src/dashboard/records.py` | `list_records` gains backward-compatible `search` (case-insensitive company substring) and `sort` (`newest` default unchanged, `oldest`, `company`); unknown sort falls back to newest. |
| `src/dashboard/views.py` | Queue route accepts `q`/`sort` query params, echoes them into context; defaults identical to before. |
| `templates/queue.html` | Search + sort controls (GET form), saved-view name/save controls, saved-views list; filter links preserve q/sort. |
| `static/app.js` | `wireQueueViews`: named views (status+q+sort from live controls) persisted to `acras.ui.queueViews.v1`; apply navigates, delete removes; renders on load. |
| `static/styles.css` / `base.html` | Queue controls styling; asset versions bumped. |
| Tests | Search narrows, oldest/company ordering, bogus-sort fallback, saved-view markup. |

### Verification (observed)

- Dashboard suites: **59 passed** (views/app/api/security/replay incl. new A3 queue test); Ruff/Pyright/module-size clean.
- Default queue behavior unchanged (needs_review, newest-first) when no view is selected; JSON API list contract unchanged (HTML route additive params only).
- Browser (rebuilt): typed `SME-MFG` + Company A-Z, saved as "Stable manufacturers" -> stored JSON `{"name":"Stable manufacturers","status":"all","q":"SME-MFG","sort":"company"}` in `acras.ui.queueViews.v1`, listed with delete affordance. (Initial capture read URL params instead of live controls; fixed and re-verified.)
- Saved views are browser-local only; nothing is sent to or stored by the backend.

### Gate

Passed 2026-12-27. Saved views browser-local; queue defaults and API contract unchanged; suites green. Phase A gate (A1-A3) ready for final validation in Stage C sequencing — B1 authorized per execution plan pending Phase A gate review.

---

## Stage B1 - Profile Registry, Startup Validation & ADR

**Date:** 2026-12-28
**Baseline:** Stage A3 at commit `885966a` plus alignment commit `22006a5`.

### Changes

| Area | Change |
| --- | --- |
| `params.yaml` | `execution_profiles` registry: threshold profiles `standard` 0.50 (default, == tier3 threshold), `strict` 0.35, `lenient` 0.65; one certified preset `promoted_xgboost_isotonic` pinned to the real bundle metrics (Brier 0.02076600434239295, AUC 0.959495523415978 from joblib inspection). |
| `src/config/loader.py` | Typed frozen `ThresholdProfileConfig`, `ModelPresetConfig`, `ExecutionProfilesConfig` (unique-id/default lookups); optional `AppConfig.execution_profiles` (additive, backward-compatible). |
| `src/config/profiles.py` (new) | `validate_execution_profiles` fail-closed: registry present, unique ids, defaults registered, `standard` == tier3 threshold, every bundle exists/loads and matches family/calibration/Brier/AUC exactly. `ProfileRegistryError` carries category only. |
| `src/dashboard/app.py` + `dependencies.py` | Lifespan validates at startup; failure sets `registry_error` and degrades `/health` scorer component with error category — never a silent model/threshold fallback. |
| `system_design.md` | ADR-037 accepted 2026-12-23 (named profiles + certified allowlist; free sliders/file pickers rejected). |
| Tests | `test_execution_profiles.py`: real-registry happy path, tampered metric, missing bundle, standard drift, duplicate ids. |

### Verification (observed)

- Focused suites: **64 passed** (profiles/app/views/api/security/replay); Ruff clean; Pyright 0 errors.
- Rebuilt app `/health` returns 200 `ready:true` with the real registry validating against the promoted bundle at startup.
- Defaults reproduce pre-Phase-8 behavior: `standard` pinned to `tier3.divergence_threshold` by validator; no request/orchestrator wiring yet (B2).
- Fail-closed falsifications covered in unit tests (tampered Brier, missing bundle, drift, duplicates).

### Gate

Passed 2026-12-28. Registry loads, defaults bit-identical, ADR-037 accepted, startup validation fail-closed. Stage B2 authorized per execution plan.

---

## Stage B2 - Request & Audit Plumbing

**Date:** 2026-12-28
**Baseline:** Stage B1 commits through `d2ba62a`.

### Changes

| Area | Change |
| --- | --- |
| `src/assessment/models.py` | `AssessmentRequest` gains additive optional `threshold_profile` / `model_preset` (None = registered default). `Tier3VersionInfo` gains stamped `threshold_profile` / `model_preset` with defaults (`standard` / `promoted_xgboost_isotonic`) so pre-Phase-8 records parse unchanged. |
| `src/assessment/orchestrator.py` | `_resolve_effective_config` resolves registry ids into a per-run effective config *copy* (threshold override; shared config never mutated); unknown ids raise before Tier 1 work. Manifest stamps effective profile/preset + threshold. |
| `src/dashboard/dependencies.py` | `AssessmentExecutor._scorer_for` resolves certified preset scorers (lazy per-bundle cache via `InProcessTier1Scorer(bundle_path=...)`); unknown ids raise `UnknownProfileError`. |
| `src/dashboard/api.py` | Unknown profile/preset -> 422 `unknown_execution_profile` before execution. |
| Tests | `test_execution_profiles_b2.py`: default stamps, strict stamps + no shared-config mutation, unknown id fail-closed. |

### Verification (observed)

- Focused suites: **99 passed** (profiles B1+B2, dashboard app/api/views/security/replay, orchestrator, audit store); Ruff clean; Pyright 0 errors.
- Default run stamps `standard` / `promoted_xgboost_isotonic` / 0.50; strict run stamps `strict` / 0.35 with `PARAMS.tier3.divergence_threshold` still 0.50 afterwards.
- Legacy compatibility (via store canonical JSON): stripping the two stamp fields from a current record revalidates with defaults and reconstructs with matching `report_sha256`.
- Replay exactness preserved: new fields default to None and `build_request` presets carry None, so `preset_id_for` equality is unchanged for default replay; non-default profiled replay requests fail the existing 422 path (covered by B4).

### Gate

Passed 2026-12-28. Plumbing green incl. legacy reconstruction; no existing record hash changes. Stage B3 authorized per execution plan.

---

## Stage B3 - Operator UI (transparency-first) + B2 canonical-digest correction

**Date:** 2026-12-28
**Baseline:** Stage B2 commits through `b2f70d6`.

### Defect found in B2 (fixed here)

B2's stamped defaults changed canonical JSON bytes for pre-Phase-8 records, so digest verification rejected every legacy record (`AuditIntegrityError: not canonical JSON` - home page 422). Correction: `canonical_record_json` excludes `threshold_profile`/`model_preset` when they hold legacy defaults, preserving legacy bytes/digests; non-default stamps remain digest-bound. Regression test `test_legacy_record_without_stamps_verifies` covers strip -> revalidate -> reconstruct with matching sha. All 4 pre-existing local records verify again.

### Changes

| Area | Change |
| --- | --- |
| `src/assessment/audit_store.py` | Canonical exclusion rule above (B2 correction). |
| `src/dashboard/views.py` | `_profile_options` (home form registry) + `_run_profile_context` (effective stamp + nondefault flag) for detail/trace/pdf. |
| `templates/index.html` | Execution-profile fieldset under mode selector: threshold profile (Standard default/Strict/Lenient with consequence descriptions) + scoring model (family/calibration/Brier/AUC); note that non-defaults are audit-stamped with banners. Disabled (locked) in offline replay. |
| `templates/_profile_banner.html` (new) | Shared non-default banner macro: profile/preset/threshold + "recorded in the audit trail". |
| `run_detail.html` / `trace.html` / `report_print.html` | Banner rendered when stamp is non-default (report + trace + PDF convergence-adjacent header area). |
| `static/app.js` | Submit includes `threshold_profile`/`model_preset` only when non-default and mode is live_gateway; fieldset disabled state follows mode. |
| Tests | `test_profile_selectors_and_nondefault_banner`: selectors on home; banner absent on default run, present on strict run detail/trace/PDF. |

### Verification (observed)

- Focused suites: **100 passed** across profiles/dashboard/orchestrator/audit-store runs during development (final combined counts in commit messages); Ruff/Pyright clean.
- Live browser: home form shows both selectors with consequence text; fieldset disabled in offline replay, enabled in live mode; legacy records list/read again after canonical fix + rebuild.

### Gate

Passed 2026-12-28. Transparency banners present on report/trace/PDF for non-defaults; defaults banner-free; legacy digests preserved. Stage B4 authorized per execution plan.

---

## Stage B4 - Falsification & Acceptance

**Date:** 2026-12-29
**Baseline:** Stage B3 commits through `55c6656`.

### Changes

| Area | Change |
| --- | --- |
| `src/dashboard/replay.py` | `preset_id_for` now rejects any request carrying a governed profile selection (fail-closed for every caller, incl. direct orchestrator use) — replay remains exact-preset-only. |
| `src/dashboard/api.py` | Orchestrator `ValueError` for unknown profile/preset ids maps to 422 `unknown_execution_profile` (previously unhandled 500 via injected runners). |
| `tests/unit/test_execution_profiles_b4.py` (new) | Differential boundary test (Standard success vs Strict escalate at identical divergence between 0.35 and 0.50; both reconstruct; stamps truthful; shared config untouched); unknown ids rejected at executor and API; unregistered preset unselectable; profiled replay fails closed. |

### Verification (observed)

- Full suite: **677 passed, 8 skipped, 89.64%** coverage. Skip breakdown: 6 container tests (Docker daemon down during that run; re-run separately below), 1 opt-in live-gateway smoke, 1 pre-existing doc-label test. Coverage dipped from 90.16% (Stage 0) due to new untested branches in profiles/exports/replay-guard paths - still far above the 70% floor.
- Container tests re-run with freshly built images: **6 passed** (Tier 1 lean boundary + dashboard health intact).
- Ruff clean; Pyright 0 errors; module-size PASS.
- Differential falsification: same evidence + boundary verdicts -> identical divergence under both profiles; escalation flips exactly at the profile threshold; both records reconstruct; defaults unchanged (Phase 7 preset hashes unaffected - covered by existing hash assertions).

### Gate

Passed 2026-12-29. All falsifications pass; full suite green; no default-profile behavior change. Stage M2 (live SSE) is next per execution plan.

---

## Stage M2 - Live SSE Streaming

**Date:** 2026-12-29
**Baseline:** Stage B4 commits through `55c6656`.

### Design (as implemented)

- Stage-boundary events ONLY (scoring_started, simulation_finished, persona_started/finished incl. repair/fallback outcome fields, convergence_finished, persisted, failed). No token streaming - personas are single-shot structured output by design.
- Event sink is observer-only: graph/orchestrator `_emit` swallows sink exceptions; execution, verdicts, and persistence are untouched by monitoring.
- Live submissions (`POST /api/v1/assessments?stream=true`, live_gateway only) return 202 + stream_id; executor runs in a daemon thread; `GET /api/v1/live/{stream_id}?since=N` replays buffered events (bounded 512) then streams; unknown stream -> 404 failed event. Offline replay stays synchronous.
- Unknown profile/preset under stream=true still 422s before any thread starts.

### Changes

| Area | Change |
| --- | --- |
| `src/agents/orchestration/graph.py` | Optional `event_sink` through build/run; persona nodes emit started/finished around the unchanged worker call. |
| `src/assessment/orchestrator.py` | Optional sink; emits scoring_started, simulation_finished (pd/rating), convergence_finished, persisted. |
| `src/dashboard/live.py` (new) | Thread-safe `EventChannel` (buffered replay + wake-on-emit), `LiveRunRegistry`, SSE frame formatting. |
| `src/dashboard/dependencies.py` | `AssessmentExecutor.run_live_async` daemon-thread runner; executor exposed on dependencies. |
| `src/dashboard/api.py` | Stream submission branch + `GET /live/{stream_id}` SSE endpoint. |
| `static/app.js` | Live submit watches EventSource and swaps to the persisted run on `persisted` event (flash shows progress meanwhile). |
| Tests | `test_live_streaming.py`: outcome-neutrality (identical bundle/status/divergence/sha; canonical payloads equal modulo run id + measured timings), SSE since-replay, unknown-profile 422 under stream. |

### Verification (observed)

- Focused suites: **55 passed** (live streams + B2/B4 profiles + dashboard replay/api + orchestrator) in final combined run; Ruff clean; Pyright 0 errors.
- Rebuilt app: `/health` 200; unknown stream id -> 404 SSE failed event (curl).
- Honest limitation: a full live submit was not exercised in this environment (no provider keys); TestClient scripted-gateway runs cover the executor/SSE wiring end-to-end, and persisted-record swap is the UI contract.

### Gate

Passed 2026-12-29. Streaming proven outcome-neutral by falsification test; sync path unchanged (rollback = ignore ?stream=true). Stage C authorized per execution plan.

---

## Stage C - Phase Validation & Sign-Off

**Date:** 2026-12-29
**Baseline:** Stage M2 commits through `01cf3a9`.

### Final validation (observed)

| Check | Result |
| --- | --- |
| Fresh image builds (`acras-tier1:stage7`, `acras-dashboard:stage7`) | Clean |
| `uv run pytest -q --cov=src --cov-report=term` | **686 passed, 2 skipped, 89.24%** (201.46 s; container tests included, daemon up) |
| `uv run ruff check .` | All checks passed |
| `uv run pyright` | 0 errors, 0 warnings, 0 informations |
| `uv run python scripts/check_module_size.py` | PASS |
| ADR consolidation | ADR-037 accepted/indexed; no other Phase 8 decision qualifies; ledger ADR-001–ADR-037 |

### Records updated

| Artifact | Update |
| --- | --- |
| `implementation_plan.md` | §6 PIR completed (no unresolved High findings; 3 in-phase defects corrected, residuals accepted); §7 closure checklist all Verified except sign-off (pending) |
| `system_design.md` | Phase 8 row **Complete**; header Phases 0–8 complete |
| `implementation_roadmap.md` | Phase 8 **Complete (closed 2026-12-29)** with close-out summary; header updated |
| `operations.md` | New §8 Customization (browser-local vs governed, profile stamps, monitoring); §9 renumbered; limitations += dark-theme contrast + live-submit no-keys notes |
| `stages_evidence.md` | Stage index corrected (B3 row) + this record |

### Gate

Passed 2026-12-29 with owner sign-off. Full suite green on final run (686 passed / 2 skipped / 89.24%); static checks clean; PIR complete with no unresolved High-severity findings; `system_design.md` Phase 8 row and roadmap updated; runbook customization section added. **Owner sign-off recorded 2026-12-29 — Phase 8 closed.**
