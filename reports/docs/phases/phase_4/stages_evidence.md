# Phase 4 — Stage Evidence

**Date started:** 2026-11-03
**Stages covered:** 0–6
**Status:** Stages 0–6 passed. Phase 4 owner sign-off recorded 2026-12-02.

- [x] Workspace operational: Python 3.12.10, `uv` 0.8.11; baseline green after the Stage 0 hygiene fix (see Stage 0 evidence).

---

## Approved Feature Set & Stage Mapping

| Feature ID | Feature | Approved SDD location | Required by stage(s) | Dependencies | Status |
| --- | --- | --- | --- | --- | --- |
| `P4-01` | Tier 3 evidence contract completion (4 typed fields + `limitations`) | `phase_4/001_tier3_persona_layer/spec.md` §2.1, `plan.md` §2 | 1 | A-05 v2 lock; D4-01; Q-3 | ✅ Complete 2026-11-03 (Stage 1) |
| `P4-02` | Persona workers (CRO / Growth / Capital) | same SDD §2.2, `plan.md` §4 | 3 | P4-01; Phase 3 gateway; D4-04/07/08 | ✅ Complete 2026-12-01 (Stage 3) |
| `P4-03` | Deterministic divergence, Tier 1 confidence, escalation | same SDD §2.3, `plan.md` §3 | 2 | D4-02/03; Q-1 | ✅ Complete 2026-11-03 (Stage 2) |
| `P4-04` | Orchestration, deterministic report, in-memory trace | same SDD §2.4, `plan.md` §5 | 4 | P4-02, P4-03; D4-04/05/06 | ✅ Complete 2026-12-01 (Stage 4) |

All four are accepted into phase scope. No candidate is deferred or rejected. P4-03 executes before P4-02 because its inputs are the `PersonaVerdict` contract and recorded fixtures, not live workers — this is the order approved in implementation plan §7.

**Boundary inherited from the plan:** Tier 1 retrain, Tier 2 parameter behavior, divergence calibration, golden-set evaluation, qualitative grounding, durable trace storage, dashboards, and Tier 3 promotion are **not** executable work in this phase.

---

## Stage Index

| Stage | Name | Gate (one line) | Falsification |
| --- | --- | --- | --- |
| 0 | Pre-Implementation Verification & Dependency Check | Baseline, approvals, dependency pin, concurrency mechanism, and Q-1 disposition are evidenced; no production code changed | Evidence reconciliation of three plan claims against the repository (no code fault) |
| 1 | Evidence Contract & Seed-Case Integrity | Four typed fields + `limitations` validate with `None` preserved; seed cases coherent; ADR-016 accepted; v1/Tier 1–2 unchanged | Force one new field to default `0.0`; the null-preservation test must fail |
| 2 | Deterministic Convergence Core | Divergence and both proxies pass property/edge tests; proxy selected per the approved criterion; truth table exhaustive; no auto-approve path | Flip the zero-weight fail-safe to `0.0`; property tests must fail |
| 3 | Persona Workers & Context Isolation | Three isolated calls validate; one repair max; isolation and uniform temperature proven; data-flow corrected | Inject another persona's rationale into one prompt; the isolation test must fail |
| 4 | Orchestration, Report & Trace | Graph runs fan-out → convergence → report; incomplete yields no report; every number traces to a typed field; trace complete | Remove one persona result from state; no report may be produced |
| 5 | Offline Acceptance & Exit-Criteria Verification | Full suite, Ruff, Pyright green; exit criteria 1–5 evidenced offline; independent mutation detected and reverted; `git status` clean | **One-time independent falsification pass** over the finished artifact |
| 6 | ADR Consolidation & Phase Sign-Off | PIR complete; ADRs and docs consolidated; exit criteria signed; Phase 5/6 entry conditions recorded; human sign-off | Documentation-to-reality audit of every closure claim |

Stages are strictly sequential. No stage starts while its predecessor's gate is failed, partial, awaiting approval, or awaiting remediation.

---

## Feature-Level SDD Integration

```text
reports/docs/phases/phase_4/
├── implementation_plan.md          # decisions (approved)
├── execution_plan.md               # this file: phase sequence + gates
├── README.md                       # phase index and status
└── 001_tier3_persona_layer/        # integrated SDD for P4-01…P4-04
    ├── spec.md                     # requirements + contracts + clarification gate
    ├── plan.md                      # design, module layout, test strategy
    └── tasks.md                     # T3-T01…T3-T16
```

The SDD follows `specification → human approval → plan → tasks → implementation → validation`. The four files are submitted for approval as **one package**; no task is executable before that approval. Feature-level task sequencing lives in `tasks.md`; the phase-level order and gates live here. A stage may cover tasks from more than one feature group only where the dependency order above makes it safe (none does in Phase 4).

---

## Implementation Evidence

### Stage 0 — Pre-Implementation Verification & Dependency Check

**Stage 0 record — 2026-11-03 (Gate 0 passed).**

| Item | Evidence |
| --- | --- |
| Starting commit | `a8cbe6c` on `main`; `origin/main` identical; clean tree; no local-only commits |
| Suite (pre-fix) | `uv run pytest -q`: 233 passed, 5 skipped, 71 warnings, 125.21 s, exit 0; post-run `git status --porcelain` clean (no R-15 mutation) |
| Static (pre-fix) | `uv run ruff check .`: 14 errors, exit 1; `uv run pyright`: 2 errors, exit 1 — pre-existing since `c1e9c6a` / `d8be010`, not caused by Phase 4 docs |
| Hygiene fix | Owner-approved, behavior-neutral: import order, unused import/vars, 8×`E501` wraps, 3×`W293`, 2 Optional guards. Files: `src/schemas/evidence_bundle.py`, `tests/unit/test_evidence_bundle_v2.py`, `tests/unit/test_offline_harness.py`, `tests/unit/test_tier2_sensitivity.py`; diff `+30/−15` (commit pending authorization) |
| Suite (post-fix) | 233 passed, 5 skipped, 90.97 s, exit 0 |
| Static (post-fix) | ruff: 0; pyright: 0 errors, 0 warnings |
| Claim 1 (fields absent) | TRUE — the four names exist only as provenance tag keys (`src/schemas/evidence_bundle.py:210-217`, `:225`); no typed fields, no `limitations` |
| Claim 2 (harness 6 tests) | TRUE — `pytest --collect-only` returns exactly 6 |
| Claim 3 (no `tier3` config) | TRUE — no `tier3:` in `params.yaml`; `langgraph` and `pydantic-ai` not installed |
| Baseline docs state (before the later system-design/blueprint split) | ADR-016 reserved with no body; duplicate Data Scientist / Financial Analyst rows in the then-current architecture section; Phase 4 row read "Not started" |
| Approvals | D4-01…D4-09 approved; SDD and execution plan approved; Q-1(`b`), Q-2, Q-3, Q-4 resolved (`spec.md` §7); implementation authorization: Stage 0 only (2026-11-03) |
| Gates | R-A closed; R-B open (R-15 GX mutation, DVC remote provisioning) — non-blocking for the decoupled Tier 3 build |
| Providers | `gemini-2.5-flash` / `openai/gpt-oss-20b` pinned; cost rates present (A-03, rate dates 2026-10-23 / 2026-10-12); live smoke opt-in (`tests/integration/test_gateway_resilience.py:799`); no credential patterns in tracked files |
| Dependency | `langgraph==1.2.19` resolves on Python 3.12.10 (dry-run; no lockfile write). It pulls `langgraph-sdk` and `langsmith` (network-capable, inert unless configured; excluded from serving by `uv sync --no-default-groups`). `pydantic-ai` absent |
| Concurrency | 3 sibling nodes × 0.4 s in a throwaway venv outside the repo: sync `invoke` 0.407 s, async `ainvoke` 0.404 s → concurrent. `ainvoke` + `asyncio.to_thread` **not required**; gateway unchanged |
| Q-1 pre-registration | Arithmetic table and owner-selected criterion frozen from `spec.md` §7; Stage 2 may not retro-fit a criterion |

**Baseline defect note.** Static checks were red at the starting commit (Wave B/C hygiene debt). The fix is recorded as a Stage 0 item; no behavior, schema, or dependency changed.

---

### Stage 1 — Evidence Contract & Seed-Case Integrity (P4-01)

**Stage 1 record — 2026-11-03 (Gate 1 passed).**

#### 1. Contract change (T3-FR-01 / T3-FR-03 / T3-FR-04)

`src/schemas/evidence_bundle.py`:

| Addition | Type | Default | Semantics |
| --- | --- | --- | --- |
| `EvidenceBundle.covenant_flags` | `list[str] \| None` | `None` | `None` = not available; never `[]` |
| `EvidenceBundle.revenue_growth_rate` | `float \| None` | `None` | `None` = not available; never `0.0` |
| `EvidenceBundle.pipeline_value_estimate` | `float \| None` | `None` | `None` = not available; never `0.0` |
| `EvidenceBundle.concentration_flag` | `bool \| None` | `None` | `None` = not available; never `False` |
| `PersonaVerdict.limitations` | `list[str]` | `default_factory=list` | Verbatim evidence gaps; empty when none |

Unchanged: `schema_version` literal (still includes `"v2"`; no `v3`), `extra="forbid"`,
`frozen=True`, `p90_pd` computed from `pd_band.p90`, v1 validation, and Tier 1/Tier 2
behavior. No existing field changed meaning.

#### 2. Provenance rules (T3-FR-02)

`DEFINED_DERIVATIONS = {"financial_ratios", "p90_pd"}`.

1. Every provenance entry tagged `synthetic` must have a non-empty key in
   `synthetic_assumptions`. This now covers all six tags, not just three; notably the
   newly typed `concentration_flag`.
2. `derived` is rejected unless it is `financial_ratios` (equal to
   `compute_financial_ratios(accounting_profile)`) or `p90_pd` (equal to
   `pd_band.p90`).
3. No cross-field requirement makes a missing Tier 3 value an error: absence remains
   `None` and the persona records a limitation (T3-FR-08, Stage 3).

#### 3. Seed-case mapping (T3-FR-01 / T3-FR-02, Q-3)

All four fields are populated from evidence already in the fixture or from an explicit
tagged-synthetic assumption. No persona verdict and no financial ratio was rewritten.

| Case | Field | Value | Provenance | Source / assumption |
| --- | --- | --- | --- | --- |
| SC-01 | `covenant_flags` | `[]` | synthetic | profile-supplied; no covenant breach |
| SC-01 | `revenue_growth_rate` | `0.10` | synthetic | assumed +10% YoY from profile; not observed |
| SC-01 | `pipeline_value_estimate` | `250000.0` | synthetic | deal-level synthetic; moderate pipeline |
| SC-01 | `concentration_flag` | `false` | synthetic | profile-supplied; no customer concentration |
| SC-02 | `covenant_flags` | `["covenant_breach_indicator"]` | synthetic | profile-supplied; covenant breach indicator present |
| SC-02 | `revenue_growth_rate` | `0.35` | synthetic | assumed +35% YoY from profile; not observed |
| SC-02 | `pipeline_value_estimate` | `750000.0` | synthetic | high deal pipeline (growth driver) |
| SC-02 | `concentration_flag` | `false` | synthetic | profile-supplied; no customer concentration |
| SC-03 | `covenant_flags` | `[]` | synthetic | profile-supplied; no covenant breach |
| SC-03 | `revenue_growth_rate` | `0.06` | synthetic | assumed +6% YoY from profile; not observed |
| SC-03 | `pipeline_value_estimate` | `300000.0` | synthetic | moderate deal pipeline |
| SC-03 | `concentration_flag` | `true` | synthetic | profile-supplied; top customer 60% of revenue |
| SC-04 | `covenant_flags` | `null` | synthetic | profile-supplied; incomplete information - missing covenant history |
| SC-04 | `revenue_growth_rate` | `null` | synthetic | no source supplied; value stays `None` |
| SC-04 | `pipeline_value_estimate` | `null` | synthetic | no source supplied; value stays `None` |
| SC-04 | `concentration_flag` | `null` | synthetic | no source supplied; value stays `None` |
| SC-05 | `covenant_flags` | `[]` | synthetic | profile-supplied; no covenant breach |
| SC-05 | `revenue_growth_rate` | `0.08` | synthetic | assumed +8% YoY from profile; not observed |
| SC-05 | `pipeline_value_estimate` | `200000.0` | synthetic | deal-level synthetic; moderate pipeline |
| SC-05 | `concentration_flag` | `false` | synthetic | profile-supplied; no customer concentration |

`financial_ratios` and `p90_pd` remain `derived` in every fixture and satisfy their
defined derivation. `tail_loss_estimate` and `capital_consumption_estimate` remain absent.

#### 4. Seed-case repairs (Q-1(b) / Q-3)

| Case | Change | Reason |
| --- | --- | --- |
| SC-01 | `pd` 0.015 → 0.010, `credit_rating` AAA → BBB, band 0.010/0.015/0.025 → 0.008/0.010/0.012 | Rating was incoherent (`pd = 0.015` maps to BBB, inclusive). Moving `pd` to the BBB bucket center makes the case coherent **and** high-confidence: proxy A 0.80, proxy B 1.00. Verdicts and ratios unchanged. |
| SC-03 | `credit_rating` BBB → BB | Latent second incoherence found by the integrity test: `pd = 0.025` maps to BB. Single-label fix; PD, band, verdicts, and ratios unchanged. |
| SC-04 | `_fixture` label → "persona-level incomplete evidence (typed fields None, conditional verdicts, HITL)" | Previous label conflated persona-level gaps with low Tier 1 confidence and claimed a missing persona although three verdicts are present. Verdicts unchanged; all four Tier 3 fields stay `None`. |
| SC-05 | New fixture `tests/fixtures/sc_05_bundle.json` | Genuine low-Tier-1-confidence case for the Stage 2 selection check: `pd = 0.0145` near the BBB/BB boundary, band 0.005/0.0145/0.050. Personas converge (all approve) so escalation is driven by Tier 1 confidence, not divergence. |

Post-repair Q-1 arithmetic (pre-registered for Stage 2; thresholds stay provisional):

| Case | pd | p10/p50/p90 | Proxy A | Proxy B | Role |
| --- | --- | --- | --- | --- | --- |
| SC-01 | 0.0100 | 0.008/0.010/0.012 | 0.800 | 1.000 | converge / high confidence |
| SC-02 | 0.0450 | 0.030/0.045/0.080 | 0.444 | 0.286 | diverge |
| SC-03 | 0.0250 | 0.015/0.025/0.045 | 0.400 | 0.571 | diverge |
| SC-04 | 0.0650 | 0.045/0.065/0.100 | 0.577 | 0.300 | persona-level incomplete |
| SC-05 | 0.0145 | 0.005/0.0145/0.050 | 0.000 | 0.100 | low Tier 1 confidence |

At the provisional threshold `0.30`, proxy B separates SC-05 (0.100) from SC-01 (1.000);
proxy A still cannot. Stage 2 performs and records the formal selection.

#### 5. ADR-016

Written in the then-current `reports/docs/architecture/system_design.md` §6 (now §3, after ADR-015), replacing the former reserved-note placeholder. It records: additive v2 change, the four fields and
`limitations`, `None` semantics, the narrowed provenance rules, the excluded loss fields,
and supersession of the former version-bump expectation (no `v3`). That resolved note
was removed from the current Open Implementation Notes during Stage 6; ADR-016 remains in §3.

**Owner acceptance:** recorded 2026-11-03. ADR-016 is accepted; Gate 1 closed.

#### 6. Falsification (D-01)

Mutation: `revenue_growth_rate` default changed from `None` to `0.0`.

```text
uv run pytest tests/unit/test_contract_fields.py::test_absent_fields_preserve_none \
  tests/unit/test_fixture_integrity.py::test_tier3_fields_populated_except_the_incomplete_case -q

FAILED test_contract_fields.py::test_absent_fields_preserve_none
E   AssertionError: assert 0.0 is None
1 failed, 1 passed
```

Restored the default to `None`; the same test passes again (included in the green runs
below). The fixture-integrity check alone does not catch the coercion because SC-04
explicitly passes `null`; the contract test is the guard.

#### 7. Verification

| Check | Result |
| --- | --- |
| New tests | `tests/unit/test_contract_fields.py` (9) + `tests/unit/test_fixture_integrity.py` (10, incl. 5 parametrized cases) = 19 |
| Targeted contract/fixture/schema run | 29 passed |
| Full suite | `uv run pytest -q`: **252 passed, 5 skipped**, 71 warnings, 85.04 s, exit 0 (final pre-push run) |
| Ruff | `uv run ruff check .`: 0 findings, exit 0 |
| Pyright | `uv run pyright`: 0 errors, 0 warnings, exit 0 |
| Post-suite tree | only intended Stage 1 files modified/untracked |
| v1 / Tier 1 / Tier 2 | unchanged; existing 233 tests still green |
| Offline harness | now loads SC-01 … SC-05; no LLM invocation |

#### 8. Gate 1 assessment

| Gate condition | Evidence |
| --- | --- |
| All contract tests pass | 19 new checks green; full suite green |
| `None` is preserved | `test_absent_fields_preserve_none`, plus falsification above |
| Seed cases validate and are internally consistent | `test_fixture_integrity.py`: completeness, rating↔PD mapping, defined derivations, synthetic assumptions, `p90_pd` |
| ADR-016 accepted | Accepted by the owner 2026-11-03 |
| v1 and Tier 1/Tier 2 unchanged | v1 contract test + full-suite regression |

No commit or push had been performed when this record was written; both were later authorized by the owner on 2026-11-03.

---

### Stage 2 — Deterministic Convergence Core (P4-03)

**Status:** Implementation complete and verified 2026-11-03. **Gate 2 passed** — divergence and both proxies pass property and edge tests; proxy B selected; escalation table fully covered; no path implies approval; import-boundary tests confirm pure modules. Included in Phase 4 owner sign-off 2026-12-02.

#### 1. Config contract (`T3-T11` / `spec.md` §3)

`Tier3Config` added to `src/config/loader.py` with all 10 fields and narrow bounds; `tier3:` added to `params.yaml` with provisional values (`calibration: provisional-phase5`). `AppConfig.tier3` wired; `test_config.py` asserts the block loads and rejects out-of-range values.

#### 2. Divergence (`T3-T06` / `plan.md` §3.1 / `spec.md` §2.3)

`src/agents/orchestration/divergence.py` (166 lines): pure function; three canonical verdicts (`approve`/`conditional`/`reject`); pair distance = `0.5 rec + 0.5 lean`; pair weight = mean confidence; divergence = confidence-weighted mean; fail-safe `1.0` when `sum(w) == 0`; `>=` threshold semantics.

Property tests (26) cover: recommendation-distance table (9 pairs), pair distance / weight arithmetic, bounded range over 3,375 parameter combinations (reduced to representative 3-confidence-pattern set with full recommendations × leans coverage — 27 combinations), permutation invariance, symmetry, monotonicity in lean spread, zero-weight fail-safe (two assertions for both identical and conflicting verdict content), and the exact threshold boundary (`[0, 1]`).

Falsification (`plan.md` §3.3): `ZERO_WEIGHT_DIVERGENCE` flipped to `0.0` → both zero-weight property tests failed (`0.0 == 1.0`); restored to `1.0` → green.

Recorded seed-case divergence values (from fixtures):

| Case | pd | Verdicts (cro / growth / capital) | Divergence |
| --- | --- | --- | --- |
| SC-01 | 0.010 | approve / approve / approve | 0.033351 |
| SC-02 | 0.045 | reject / approve / conditional | 0.586197 |
| SC-03 | 0.025 | approve / conditional / reject | 0.540199 |
| SC-04 | 0.065 | conditional / conditional / conditional | 0.097917 |
| SC-05 | 0.0145 | approve / approve / approve | 0.016597 |

Note: SC-04's low divergence reflects the identical `conditional` recommendations; the fixture's incomplete-evidence design is captured by the escalation logic's `person_failure` row (not by divergence — a deliberate separation preserved by the approved criteria and by `plan.md` §4).

A sign-inversion mutation (`lean_distance` changed to `abs(a.lean + b.lean)`) was also tested: property and seed tests failed; restored.

#### 3. Tier 1 confidence proxies (`T3-T07` / `plan.md` §3.2 / `spec.md` §2.3)

`src/agents/orchestration/tier1_confidence.py` (193 lines): both proxies pure; proxy A (band dispersion) with `p50 <= 0` fail-safe and `ref` validation; proxy B (rating-boundary margin) with inclusive bucket mapping, boundary = `0.0`, bucket-center = `1.0`, open-ended top/bottom buckets handled via nearest finite bucket's half-width, out-of-range `0.0`.

Edge tests cover: `p50 <= 0` fail-safe, out-of-range `pd`, boundary `0.0` at each bracket cut, bucket-center `1.0`, near-boundary (SC-05 at 0.0145 → `0.100`), open-ended AAA (0.000 → `1.0`, 0.001 → `0.0`), and malformed-threshold-table rejection.

Recorded proxy comparison (`reference_width = 2.0`, `threshold = 0.30`):

| Case | A | B | Notes |
| --- | --- | --- | --- |
| SC-01 | 0.800 | 1.000 | High-confidence; B at bucket center |
| SC-02 | 0.444 | 0.286 | Diverge |
| SC-03 | 0.400 | 0.571 | Diverge |
| SC-04 | 0.577 | 0.300 | Incomplete (Tier 1 confidence at provisional threshold exactly) |
| SC-05 | 0.000 | 0.100 | Low-confidence reference; below threshold |

**Selection (`T3-T08`):** Both proxies separate SC-05 (`A = 0.0 < 0.30`; `B = 0.100 < 0.30`) from SC-01 (`A = 0.800 >= 0.30`; `B = 1.000 >= 0.30`). The approved Q-1 criterion is satisfied. Per Q-1(b) and `spec.md` §4, `rating_boundary_margin` (proxy B) is selected: it measures decision stability (distance to the nearest rating boundary), which aligns with FR8's definition of confidence; `band_dispersion_ref` preserved as fallback. `params.yaml`: `proxy: "rating_boundary_margin"`.

The rejected option (a) — select A, no fixture edits — remains documented in `spec.md` §7.

#### 4. Escalation (`T3-T09` / `plan.md` §3.3 / `spec.md` §4)

`src/agents/orchestration/escalation.py` (222 lines): typed outcome (`success`/`escalate`/`incomplete`); fixed precedence; stable reason codes; `incomplete` suppresses all escalation reasons; no implicit approval (`status` enum excludes any approval value; no `approve` field in outcome model); `success` carries `human_review_required = False`; `escalate`/`incomplete` always `True`.

Every escalation table row covered by dedicated tests (22):

| Row | Status | Reasons | Review |
| --- | --- | --- | --- |
| 3 valid verdicts, divergence < thr, conf >= thr | `success` | `()` | `False` |
| divergence >= thr | `escalate` | (`DIVERGENCE_THRESHOLD`,) | `True` |
| conf < thr | `escalate` | (`TIER1_CONFIDENCE_BELOW_THRESHOLD`,) | `True` |
| fallback provider | `escalate` | (`FALLBACK_PROVIDER`,) | `True` |
| persona invalid after repair | `incomplete` | (`PERSONA_INVALID_AFTER_REPAIR`,) | `True` |
| gateway failure | `incomplete` | (`GATEWAY_FAILURE`,) | `True` |
| gateway timeout | `incomplete` | (`GATEWAY_TIMEOUT`,) | `True` |
| bound exceeded | `incomplete` | (`BOUND_EXCEEDED`,) | `True` |
| cost unknown | `escalate` | (`COST_UNKNOWN`,) | `True` |

Precedence verified: when `incomplete` and `escalate` conditions co-exist, `incomplete` wins and `escalate` reasons are suppressed; when `escalate` and `success` co-exist (should not happen in production, but defensively tested), `escalate` prevails; `success` never has reasons or requires review.

No `approve` / `approved` / `authorized` value exists anywhere in the module; the lookup confirms `Tier3Status` = `{success, escalate, incomplete}` and the `Status` enum excludes all approval words.

End-to-end seed test (`test_seed_cases_end_to_end_escalation`) asserts the recorded outcome per fixture (SC-01 `success`; SC-02/03 `escalate`; SC-05 `escalate` via `tier1_confidence_below_threshold`; SC-04 `success` — the fixture's complete `conditional` verdicts converge, and its persona-level evidence gaps are handled by the `limitations` contract, not by divergence or escalation; this separation is intentional and preserved).

#### 5. Import-boundary proof (`convergence_purity` / `T3-FR-11`)

`tests/unit/test_convergence_purity.py` (6 assertions): static AST inspection asserts that `divergence.py`, `tier1_confidence.py`, and `escalation.py` import no gateway/network/model modules and contain no `open`/`eval`/`exec`/`__import__` calls. No dependency on the gateway circuit breaker, no provider adapter import, no `httpx` or `requests` reference.

#### 6. Falsification (`plan.md` §3.3 / Stage 2 actions)

Two mutations demonstrated and restored green:
- `divergence.py`: `ZERO_WEIGHT_DIVERGENCE` set to `0.0` → 2 property tests failed (`0.0 == 1.0`); restored to `1.0`.
- `divergence.py`: `lean_distance` formula inverted (addition instead of subtraction) → property, arithmetic, and seed tests failed; restored to subtraction.

Both mutations were minimal (single-line, no structural change); both were detected by the property tests (not only by the seed-case test), confirming the guard's sensitivity.

#### 7. Verification

| Check | Evidence |
| --- | --- |
| Divergence property (range, permutation, symmetry, monotonicity, zero-weight, boundary) | 26 tests green |
| Tier 1 proxies (A + B, edge + analytic) | 36 tests green; 5 fixture-driven seed assertions |
| Escalation (9 table rows + precedence + consistency) | 22 tests green |
| Import-boundary (AST) | 6 assertions green |
| Config (Tier 3 load + invalid bounds) | 10 tests green |
| Falsification (2 mutations + restore) | Both mutations detected; both restored green |
| Full suite (`pytest -q`) | 354 passed / 5 skipped |
| Ruff (`ruff check .`) | 0 findings |
| Pyright | 0 errors / 0 warnings |
| Module-size check (`check_module_size.py`) | Divergence 166 / Proxy 193 / Escalation 222 / Purity 85: all < 1000-line ceiling |
| No code-behavior change to Tier 1 / Tier 2 / v1 | Full regression green |

`tests/unit/test_config.py` was updated to include `Tier3Config`, the tier3 block assertions, and the invalid-value tests; the original 143-line file grew to 211 lines, staying well below the module-size ceiling.

`tests/unit/test_contract_fields.py` and `test_fixture_integrity.py` (19 Stage 1 tests) remain green; Stage 2 introduces 107 new assertions across 5 new files (plus 4 updated references in the fixtures/references tests), with zero overlap in responsibilities.

`tests/unit/test_offline_harness.py` (SC_MAP includes SC-05) continues to load all fixtures without LLM invocation.

`tests/unit/test_convergence_purity.py` is the structural guard: future edits that import a gateway adapter or network client will fail the AST assertions, not just a runtime check.

No commit or push has been performed for Stage 2; authorization is requested per `.agents/workflows/git_ops.md`.

---

### Stage 3 — Persona Workers & Context Isolation (P4-02)

**Status:** Implementation complete and verified 2026-12-01. **Gate 3 passed** — three validated isolated persona calls, one repair maximum, uniform temperature, no cross-persona content, and the architecture data-flow corrected to the implemented boundary. Included in Phase 4 owner sign-off 2026-12-02.

#### 1. Shared digest and persona prompts (`T3-T10` / `plan.md` §4 / `spec.md` T3-FR-05/09)

- `src/agents/prompts/digest.py` (200 lines): one deterministic, persona-neutral rendering of typed bundle fields in fixed order; floats use fixed 6-decimal formatting; `None` renders as the literal `not available` (never `0.0`, `[]`, or `False`). The digest deliberately omits `persona_verdicts` and `raw_features`, so no builder can receive a peer's verdict or the raw evidence trace.
- `cro.py` (44), `growth.py` (45), `capital.py` (46): each exposes `build_messages(bundle)` and `missing_required(bundle)` plus its role framing, mandate, and rubric. Rubric mapping matches `plan.md` §4: CRO `p90_pd`/`covenant_flags`/`credit_rating`; Growth `revenue_growth_rate`/`pipeline_value_estimate` with `financial_ratios` context; Capital `concentration_flag`/`p90_pd`/`credit_rating` with `financial_ratios` context.
- Every prompt carries the approved Q-4 lean anchor table (`+1.0`, `+0.5`, `0.0`, `-0.5`, `-1.0`), the canonical `approve`/`conditional`/`reject` literals, and the explicit rule that `lean` and `recommendation` may diverge.
- Builders take only the shared `EvidenceBundle`; no builder accepts another persona's output or module state.

#### 2. Persona worker (`T3-T11` / `plan.md` §4 / `spec.md` T3-FR-06/07)

`src/agents/persona_worker.py` (235 lines):

- Builds `GatewayRequest` with `json_mode=True`, `temperature=0.0`, `max_tokens=config.max_tokens_per_persona`, and the caller's `correlation_id`.
- Calls `GatewayService.complete` through a `Protocol`; imports only `src.gateway.contracts`, so no provider SDK or adapter is reachable.
- Uses `with_bounded_repair(call, parse, max_repairs=1)`. The single re-ask appends one user-role `REPAIR_NOTE` that names the failure class only; invalid completion text is never echoed into the request, result, or metadata.
- `parse` rejects: schema-invalid JSON, a verdict whose `persona` differs from the invoked persona, and a verdict that omits `limitations` when required evidence is `None`.
- Returns typed `PersonaResult` (`verdict | failure_reason`), `repair_used`, and sanitized `PersonaAttempt` records (provider, model, latency, usage, cost, fallback flag, finish reason, error category). No raw completion text is retained.
- Gateway failures map to `PersonaFailureReason.GATEWAY_FAILURE`; `TIMEOUT_ERROR` maps to `GATEWAY_TIMEOUT`; exhausted schema repair maps to `INVALID_AFTER_REPAIR`. `run(..., max_repairs != 1)` raises, so the one-repair budget cannot be silently widened.

#### 3. Isolation and rubric honesty (`T3-T12` / `spec.md` T3-FR-05/08)

`tests/unit/test_persona_isolation.py` (183 lines, 15 tests):

| Guard | Assertion |
| --- | --- |
| Cross-persona key | For each persona request on SC-03, no other persona key matches as a whole word (case-insensitive) |
| Cross-persona verdict | No other persona's recorded rationale appears in the outbound request |
| Digest neutrality | The user digest is byte-identical across all three personas |
| System prompt separation | The three system prompts differ; only role/rubric framing varies |
| No peer verdicts | `persona_verdicts` and every recorded rationale are absent from the digest |
| Missing evidence | SC-04 renders all four absent fields as `not available`; the digest never contains `None` |
| Determinism | Two renders of the same bundle are equal |
| Uniform temperature | Every persona call uses `temperature=0.0` and `json_mode=True` |
| Builder contract | `build_messages` accepts only the shared `bundle` parameter |
| Import boundary | AST scan of `src/agents/**/*.py` finds no `openai`, `groq`, `anthropic`, `google`, or `vertexai` import |

`tests/unit/test_persona_worker.py` (254 lines, 14 tests) covers request shape, success metadata, one-repair recovery, no-echo repair note, double-invalid failure, missing-field `limitations` enforcement, persona mismatch, typed gateway errors, repair-budget guard, and raw-text non-retention. All 29 Stage 3 tests use a fake gateway only.

#### 4. Architecture correction (then-current `system_design.md` §3 / D-02)

Diff recorded:

- Removed the duplicate `Data Scientist Agent` and `Financial/Domain Analyst Agent` rows; they described deterministic Tier 1/2 responsibilities and implied two extra LLM agents.
- Replaced the three separate persona rows with one boundary row: `Tier 3 persona nodes (LLM)` — exactly CRO, Growth, Capital; the only LLM nodes in the graph.
- Corrected §5 step 4, which still assigned the rating mapping and ratio computation to those removed agents; it now attributes them to Tier 1 and Tier 2 and states they are neither agents nor LLM nodes.
- Updated the Phase 4 status row and implementation-plan PIR rows to reflect Stage 3. After the later document split, the as-built status is in `system_design.md` §2 and target diagram/components are in `blueprint.md` §3–4.

#### 5. Falsification (`plan.md` §4 / Stage 3 actions)

- **Cross-persona injection:** temporarily made the digest append every `persona_verdicts` rationale. The isolation suite failed 5 assertions (peer key, peer rationale, digest neutrality, missing-marker purity); backup restored and the suite returned green (15 passed). Evidence: injected run `5 failed, 10 passed`; restored run `15 passed`.
- **Double invalid JSON:** `test_double_invalid_output_fails_without_coercion` returns two unusable payloads and asserts `verdict is None`, `failure_reason == INVALID_AFTER_REPAIR`, exactly two requests, and `repair_used is True`. The worker never substitutes a default verdict.
- **Repair budget:** `test_repair_budget_cannot_be_widened` asserts `max_repairs=2` raises before any gateway call.

#### 6. Verification

| Check | Evidence |
| --- | --- |
| Stage 3 tests (worker + isolation) | 29 passed |
| Falsification: cross-persona rationale injection | 5 isolation assertions failed, then restored green |
| Falsification: double invalid JSON | Failure reported; no coerced verdict |
| Full suite (`pytest --ignore=tests/benchmarks -q --cov=src`) | 383 passed / 2 skipped; coverage 86.65% |
| Ruff (`uv run ruff check src tests`) | All checks passed |
| Pyright (`uv run pyright`) | 0 errors / 0 warnings |
| Module-size ceiling | Largest new module `persona_worker.py` 235 lines, well under 1000 |
| Tier 1 / Tier 2 / v1 behavior | Full regression green; no deterministic code changed |

**Deviations / notes**

- CRO's supporting-evidence list is empty to match the approved rubric exactly (the digest still renders all typed fields).
- Provenance is rendered for every tag present on the bundle, not only the four Tier 3 interpretation fields, so a persona can see whether `financial_ratios`/`p90_pd` are `derived` or `synthetic`.
- Benchmark tests were excluded from the coverage run because the latency gate is flaky under instrumentation; they remain part of the default suite configuration.
- No commit or push has been performed for Stage 3; authorization is requested per `.agents/workflows/git_ops.md`.

---

### Stage 4 — Orchestration, Report & Trace (P4-04)

**Status:** Implementation complete and verified 2026-12-01. **Gate 4 passed** — all three outcomes run end-to-end offline, every report number traces to a typed field, the trace is complete, configured bound breaches yield `incomplete`, and no incomplete path yields a report. Included in Phase 4 owner sign-off 2026-12-02.

#### 1. Dependency (D4-04 / Stage 0 pin)

- `pyproject.toml`: added `[dependency-groups] tier3 = ["langgraph==1.2.19"]` and included `tier3` in `[tool.uv] default-groups`. `uv sync` installed `langgraph==1.2.19` plus its transitive packages; `pydantic-ai` remains absent.
- The graph uses the Stage 0-verified mechanism: sync `graph.invoke` executes the three sibling persona nodes concurrently; no async gateway change was introduced.

#### 2. Graph (`T3-T13` / `plan.md` §5 / `spec.md` T3-FR-05/10/13)

`src/agents/orchestration/graph.py` (411 lines):

- Typed state: required `bundle`, `correlation_id`, `persona_results`; optional convergence/report fields. `persona_results` uses a persona-keyed merge reducer so concurrent sibling writes cannot overwrite one another.
- Static edges: `START → {cro, growth, capital} → converge → report → END`. Exactly three LLM nodes; no agent-to-agent edges. Persona nodes receive only the shared bundle and correlation id, so no peer result is readable before fan-in.
- `converge_results` is exposed separately and fails safe on a missing slot: it records a `GATEWAY_FAILURE` for the absent persona, so a two-persona fan-in cannot be mistaken for agreement.
- `Tier3Outcome` enforces `report is None` exactly when `status == "incomplete"`; a report must match the outcome status. The model carries no approval field.
- `run_tier3` measures the wall clock from run start and assembles the in-memory trace after the graph completes.

#### 3. Report (`T3-T14` / `spec.md` T3-FR-15/16 / D4-05)

`src/agents/orchestration/report.py` (261 lines):

- Typed `Tier3Report` with `company_id`, `credit_rating`, `pd`, the three PD-band values, outcome/reasons, divergence and threshold, confidence proxy/value, and three attributed persona blocks.
- Fixed-order Markdown renders only typed fields: floats use 6-decimal formatting, absence renders as `not available`. Persona `rationale` is copied verbatim under an attributed heading; `limitations` are listed separately.
- No timestamp, random value, LLM call, or gateway import. Rendering is byte-identical across repeated runs with identical inputs.
- `build_report` rejects `incomplete` and rejects any verdict set that is not exactly `cro`/`growth`/`capital`, so a partial or averaged report cannot be constructed.

#### 4. Trace and bounds (`T3-T15` / `spec.md` T3-FR-17/18 / D4-06/07)

`src/agents/orchestration/trace.py` (188 lines):

- Immutable `Tier3Trace`: correlation id, per-persona verdict/failure, per-persona attempts and repair flag, sanitized provider-attempt events, divergence inputs/output, proxy and value, status, reasons, review flag, unknown-cost flag, and measured bounds.
- Attempt records mirror provider, model, latency, usage, cost, fallback, finish reason, and error category; raw prompt and completion text are never stored.
- Measured bounds: gateway calls, total tokens, per-attempt completion tokens, elapsed wall clock, total cost, and `cost_unknown`.
- Bound semantics: a call/token/time/cost breach produces `incomplete` with `bound_exceeded` and no report. The run does not truncate, average, or downgrade the output.
- Unknown cost follows Q-2: `cost_unknown=True` → `escalate` with `cost_unknown`; cost is never recorded as `$0`.

#### 5. Tests (`tests/unit/test_tier3_graph.py`, 435 lines, 16 tests)

All tests use `PersonaGateway`, a per-persona fake gateway; no provider SDK, network, or live model.

| Test | Assertion |
| --- | --- |
| `test_convergent_run_succeeds_with_report` | `success`, no reasons, report present, 3 gateway calls |
| `test_divergent_run_escalates_with_flagged_report` | `escalate`, `divergence_threshold`, HITL flag, flagged report |
| `test_failed_persona_is_incomplete_without_report` | `incomplete`, `gateway_failure`, `report is None`, typed persona failure |
| `test_report_numbers_trace_to_bundle_and_trace_fields` | Every report number equals its bundle/trace field and appears at fixed precision |
| `test_trace_records_every_required_section` | Correlation id, 3 persona traces, 3 provider events, divergence input/output, proxy/value, status/reasons, bounds |
| `test_graph_has_exactly_three_llm_nodes_and_no_peer_context` | Node set is exactly personas + converge + report; one persona marker per request; no peer rationale |
| `test_missing_persona_result_is_incomplete_and_never_reported` | Falsification: two-persona fan-in → `incomplete`; `build_report` raises |
| `test_exceeded_bounds_stop_with_incomplete_and_no_report` | Call, token, and cost breaches each → `incomplete`, no report |
| `test_wall_clock_bound_stops_with_incomplete_and_no_report` | 61 s elapsed → `incomplete`, `time` breach, no report |
| `test_unknown_cost_escalates_and_is_never_recorded_as_zero` | `escalate`, `cost_unknown`, total cost stays `None` |
| `test_partial_cost_knowledge_does_not_report_a_partial_total` | One unknown attempt → `cost_unknown`, total cost `None`, never a partial sum |
| `test_report_quotes_rationale_verbatim_and_lists_limitations` | Verbatim rationale and limitations in the report |
| `test_report_rendering_is_deterministic` | Repeated runs render identical Markdown and models |
| `test_two_persona_averaged_report_is_impossible` | Incomplete run yields no report; a 2-verdict report raises |

#### 6. Falsification (Stage 4 actions)

- **Remove one persona result:** the falsification test builds a graph-state fan-in with `cro` and `growth` only. `converge_results` returns `divergence=None` and `incomplete` with `gateway_failure`; the report builder refuses the two-verdict set with `exactly 3 verdicts`. Targeted run: `2 passed, 13 deselected`.
- **Two-persona average:** the same test asserts the runtime outcome carries `report is None`, and constructing an averaged two-persona report raises. No partial report path exists.

#### 7. Verification

| Check | Evidence |
| --- | --- |
| Stage 4 tests | 16 passed |
| Stage 4 falsification tests | 2 passed |
| Full suite (`pytest --ignore=tests/benchmarks -q --cov=src`) | 396 passed / 5 skipped; coverage 87.74% |
| Ruff (`uv run ruff check src tests`) | All checks passed |
| Pyright (`uv run pyright src tests`) | 0 errors / 0 warnings |
| Module sizes | `graph.py` 411, `report.py` 261, `trace.py` 188 — under the 1000-line ceiling |
| Tier 1 / Tier 2 / v1 behavior | Full regression green; no deterministic calculation changed |

**Deviations / notes**

- Bounds are measured at convergence and a breach returns `incomplete`; in-flight calls are not pre-empted. The call bound is structurally guaranteed by 3 personas × at most 1 repair = 6, and the breach path never truncates a report.
- The wall-clock clock is injectable so the 60 s bound is proven deterministically without a slow test.
- Benchmark tests remain excluded from the coverage run for the documented latency-gate reason.
- `build_tier3_graph` returns `Any` because the LangGraph nodes are registered through a local `_StateNode` protocol; the graph surface is otherwise typed.
- No commit or push has been performed for Stage 4; authorization is requested per `.agents/workflows/git_ops.md`.

---

### Stage 5 — Offline Acceptance & Exit-Criteria Verification

**Status:** Implementation and verification complete 2026-12-02. The Stage 5 acceptance criteria and clean-tree condition are evidenced.

#### 1. Offline acceptance harness (`T3-T16` / T3-FR-10…16)

`tests/unit/test_offline_harness.py` now replays fixture verdicts through `converge_results`, which invokes the production deterministic divergence, confidence, and escalation functions, and assembles reports with `build_report`. No gateway or live provider is used.

| Case | Evidence |
| --- | --- |
| SC-01 converge | `success`; structured PD/rating/band fields match the fixture; attributed verdicts/rationales are preserved; report states human decision authority and no automatic approval. |
| SC-02 engineered divergence | Distinct `reject` / `approve` / `conditional` verdicts; divergence reaches the configured provisional threshold; `escalate`, `divergence_threshold`, HITL flag, and flagged report. |
| Injected persona failure | A typed `GATEWAY_FAILURE` replaces Capital's result; outcome is `incomplete`, divergence is absent, and report is `None`. Attempting report construction with two remaining verdicts raises; no partial/averaged report. |
| SC-04 evidence gaps | All three recorded verdicts are present; missing evidence is not conflated with a worker failure. The harness no longer labels this fixture as the incomplete execution case. |
| Outcome coverage | An explicit acceptance test asserts `success`, `escalate`, and `incomplete` are all exercised. |

The harness increased from 6 to 9 tests. The first red run caught an incorrect exact-zero divergence expectation: the unanimous recommendations have different leans, so actual divergence is positive but below threshold. The assertion was corrected to reflect the approved formula, not to change production behavior.

#### 2. Independent falsification

A fresh reviewer pass used one scratch pytest plugin (outside the repository) to monkeypatch `graph.evaluate_escalation` to return a valid `success` outcome, simulating a disabled incomplete/failure guard. Command: `uv run pytest -q -p reviewer_mutation tests/unit/test_offline_harness.py::test_offline_harness_injected_persona_failure_has_no_partial_report` with `PYTHONPATH` including the temporary plugin directory. The test failed as expected (exit 1 at the report-path invariant, `divergence is not None`). The plugin and temporary directory were removed. No repository files were changed by the pass; status remained the expected single modified test file.

#### 3. Invariant boundary evidence

| Invariant | Evidence |
| --- | --- |
| INV-1 — LLM output cannot enter Tier 1/Tier 2 calculations | Source scan found no `src.agents`, `src.gateway`, or `PersonaVerdict` references in `src/tier1_ml/` or `src/tier2_simulation/`; Tier 1/Tier 2 regression tests passed in the full suite. |
| INV-2 — one versioned evidence bundle | Persona digest and graph tests prove the shared bundle boundary and exclude peer verdicts/raw features from persona context; Stage 5 replay uses one validated fixture bundle. |
| INV-5 — uniform persona temperature | `test_request_shape_is_uniform_across_personas` and `test_every_persona_uses_temperature_zero`; both in the focused run. |
| INV-6 — provider calls stay behind the gateway | `test_agents_package_imports_no_provider_sdk`; all replay tests are offline and inject no gateway/provider. No gateway implementation changed. |
| INV-9/10 — review and no auto-approval | Exhaustive escalation tests, graph incomplete/no-report tests, `test_no_outcome_implies_approval`, `test_two_persona_averaged_report_is_impossible`, and explicit Stage 5 report assertions. |

#### 4. Verification

| Check | Command | Result |
| --- | --- | --- |
| Offline harness | `uv run pytest tests/unit/test_offline_harness.py -q` | 9 passed |
| Focused invariant/control tests | `uv run pytest tests/unit/test_offline_harness.py tests/unit/test_tier3_graph.py tests/unit/test_divergence.py tests/unit/test_escalation.py tests/unit/test_convergence_purity.py tests/unit/test_persona_worker.py tests/unit/test_persona_isolation.py -q` | 108 passed |
| Full suite + coverage | `uv run pytest --ignore=tests/benchmarks -q --cov=src` | 399 passed, 5 skipped, 71 dependency deprecation warnings; 87.74% coverage; exit 0; 136.97 s |
| Ruff | `uv run ruff check .` | All checks passed |
| Pyright | `uv run pyright` | 0 errors, 0 warnings |
| Module size | `uv run python scripts/check_module_size.py` | Pass; all files under 1,000 lines |
| Diff whitespace | `git diff --check` | Pass |
| Dependencies | Manifest/lock diff and text check | `pyproject.toml` and `uv.lock` unchanged; no `pydantic-ai` declaration or lock entry; serving dependency set unchanged |
| Secret/log hygiene | Pattern scan of `src/`, `tests/`, `logs/` | No Google/Groq/OpenAI key or secret-assignment pattern matches; `logs/` is empty; fixtures are synthetic SC-01…SC-05 cases |
| Docker image | `docker info --format '{{.ServerVersion}}'`; `docker build --tag acras:stage5-verification .`; `docker image inspect acras:stage5-verification --format '{{.Id}} {{.Config.User}}'` | Docker Desktop Linux Engine 29.1.3; build passed; image ID `sha256:0a66b2bbf438d617e388bd0e82fb461cd15b0a07fcfa6081730364256461a4c7`; configured runtime user `acras` |
| Live provider smoke | Not run | Optional, not a Stage 5 gate; no credentials or live calls used |

The full suite reported five skips and 71 NumPy/joblib deprecation warnings; no test failures. No GX fixture or other suite-induced working-tree mutation occurred. At evidence-capture time, only the intended Stage 5 test and evidence/status files were modified.

#### 5. Scope and limitations

- Only the offline harness and Stage 5 evidence/status records changed; no production code, thresholds, dependencies, provider configuration, or Tier 1/Tier 2 behavior changed.
- Seed-case outcomes prove contract behavior only. They do not establish threshold calibration, grounding quality, or population performance; those remain Phase 5 work.
- Stage 5's clean-tree condition was confirmed after the ordered tests/docs pushes. Stage 6 was authorized by the owner on 2026-12-02.

---

### Stage 6 — ADR Consolidation & Phase Sign-Off

**Status:** Documentation-to-reality audit, PIR, and downstream-entry records complete. Gate 6 passed and Phase 4 was signed off by the owner on 2026-12-02.

#### 1. Requirement and exit-criteria validation

| Requirement set | Implementation and evidence | Result |
| --- | --- | --- |
| T3-FR-01…04 — evidence contract | `EvidenceBundle` v2, provenance rules, null-preserving fields, `limitations`; Stage 1 contract/fixture tests and accepted ADR-016. | PASS |
| T3-FR-05…09 — persona workers | Three role-specific prompts, isolated contexts, uniform temperature, gateway-only calls, one repair; Stage 3 worker/isolation tests and injection falsification. | PASS |
| T3-FR-10…14 — convergence/HITL | Pure divergence, both confidence proxies, complete escalation table and precedence; Stage 2 property/edge/table tests. | PASS |
| T3-FR-15…18 — report/trace/bounds | Deterministic report, incomplete→no report, complete in-memory trace; Stage 4 graph tests and Stage 5 fixture replay. Time/cost detection is post-run and token cap is per attempt; owner accepted this limitation on 2026-12-02. | PASS WITH ACCEPTED LIMITATION |
| Phase 4 exit criteria 1–5 | SC-01 coherent success; SC-02/03 distinct verdicts and divergence escalation; SC-05 low-confidence escalation; typed failure yields incomplete/no report; invariant and offline harness evidence. | PASS |
| PRD FR13 — Tier 3 promotion gate | Explicitly Phase 5 scope; no promotion/calibration claim made in Phase 4. | DEFERRED BY APPROVED SCOPE |

#### 2. Recomputed fixture outcomes

Stage 6 re-ran the current `converge_results` implementation against all five recorded `EvidenceBundle` fixtures and `params.yaml` thresholds:

| Case | Divergence | Tier 1 confidence (selected proxy B) | Outcome / reasons |
| --- | ---: | ---: | --- |
| SC-01 | 0.033351 | 1.000000 | `success` |
| SC-02 | 0.586197 | 0.285714 | `escalate`: divergence and low confidence |
| SC-03 | 0.540199 | 0.571429 | `escalate`: divergence |
| SC-04 | 0.097917 | 0.300000 | `success`; all three recorded conditional verdicts are valid, and confidence equal to the threshold does not escalate |
| SC-05 | 0.016597 | 0.100000 | `escalate`: low confidence |
| Injected Capital gateway failure | Not computed | — | `incomplete`; report is `None` |

The seed set is synthetic and small. These observations verify implementation behavior only; they do not establish calibration, grounding quality, or population performance.

#### 3. ADR and implementation-diff audit

- ADR-016 is present and matches the v2 schema, provenance, `limitations`, and excluded-field contract. Its former reserved-field note has been removed from current Open Implementation Notes (§4); the target diagram in `blueprint.md` §3 and the implemented graph evidence show exactly three persona LLM nodes. ADR-001…ADR-034 remain the complete ledger; Stage 6 adds no ADR because it introduces no new architectural decision.
- Reviewed the Phase 4 implementation history from the Stage 0 baseline (`a8cbe6c`) through Stage 5. Production changes are confined to the approved EvidenceBundle/configuration, Tier 3 prompts/workers/orchestration/report/trace, and the approved `langgraph==1.2.19` dependency group. No files changed under `src/tier1_ml/`, `src/tier2_simulation/`, or `src/gateway/`; no provider/model swap, retraining, promotion-gate change, durable storage, or dashboard was introduced.
- `tests/unit/test_tier2_sensitivity.py` has only whitespace normalization in the Phase 4 diff; no Tier 2 behavior change.
- Reconciled stale status/cross-reference records in the system design, roadmap, README, Phase 4 index, SDD status headers, scoping checklist, and persona architecture note.

#### 4. Stage 6 verification

- Recomputed fixture outcomes with `uv run python -` using current `load_params()`, `EvidenceBundle`, and `converge_results`; values match the Stage 2 evidence table.
- Focused invariant/control suite: 108 passed. `uv run ruff check .`: passed. `uv run pyright`: 0 errors, 0 warnings. `git diff --check`: passed.
- The full suite was not rerun in Stage 6 because no source or test code changed after the Stage 5 full-suite run; Stage 5's `399 passed / 5 skipped` result remains the current full-suite evidence.

#### 5. Residuals and ownership

| Residual | Owner / disposition | Downstream boundary |
| --- | --- | --- |
| Post-run time/cost checks, no in-flight cancellation, and per-attempt 1,024 completion-token limit | Project owner explicitly accepted as a Phase 4 limitation on 2026-12-02; documented in the PIR and execution plan. No hard preventive cap is claimed. | Any stricter production execution/cost cap needs a separately approved change. |
| Provisional thresholds; five synthetic fixtures | Phase 5 owner; approved Phase 4 deferral. | Phase 5 golden-set calibration and promotion gate. |
| Gate R-B open items: GX mutation remediation (R-15), DVC remote/clean-clone (R-14), and Tier 1 freeze/retrain decision (A-04) | Project owner; remain open as recorded in `pre-phase_4_remediation/remediation_plan.md`. Not blockers to the decoupled Phase 4 build. | Required before the raw-row demo and Phase 5 model-promotion work. |
| Optional R-12 ADR references adjacent to Tier 2 parameters | Project owner; remediation record conditions these references on retaining the configuration code-link convention. | Documentation follow-up only; not a Phase 4 or Phase 5 promotion prerequisite. |
| Durable trace and dashboard | Phase 6 owner; approved D4-06 deferral. | Phase 6 consumes `src/agents/orchestration/trace.py`'s `Tier3Trace`; persistence is not implemented. |

#### 6. Next-phase entry conditions and sign-off

- **Phase 5 planning inputs:** `divergence.py`, `escalation.py`, provisional `tier3:` settings in `params.yaml`, outcomes above, and fixtures SC-01…SC-05. Phase 5 implementation is not authorized by this record.
- **Phase 6 planning input:** `Tier3Trace` from `src/agents/orchestration/trace.py`; no persistent trace store exists.
- **Human decision:** The owner explicitly approved Phase 4 closure on 2026-12-02, accepting the residual limitations above. Phase 5 may enter planning; its implementation still requires separate authorization.
