# Phase 8 — Stage Evidence

**Phase:** 8 — Governed Customization & User Preferences
**Status:** Stage 0 passed 2026-12-23 — Stage A1 not started.
**Authority:** `execution_plan.md` controls the stage sequence and gates; this file records observed stage evidence and outcomes.

---

## Stage Index

| Stage | Name | Status | Evidence |
| --- | --- | --- | --- |
| 0 | Baseline Verification & Roadmap Enrollment | ✅ Passed — 2026-12-23 | This record |
| A1 | Display Preferences | Not started | — |
| A2 | Report View Options & Export | Not started | — |
| A3 | Saved Queue Views | Not started | — |
| B1 | Profile Registry, Startup Validation & ADR | Not started | — |
| B2 | Request & Audit Plumbing | Not started | — |
| B3 | Operator UI & Transparency Banners | Not started | — |
| B4 | Falsification & Acceptance | Not started | — |
| C | Phase Validation & Sign-Off | Not started | — |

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
