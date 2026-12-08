# Remediation Proposal — Tier 3 Golden-Set Label Grounding

**Status:** APPROVED — owner approved Option A on 2026-12-07. Offline re-authoring and scorecard run authorized; Stage 4 candidate re-run still requires separate authorization.
**Feature:** P5-01 (evaluation evidence); affects the Stage 3 criterion and the Stage 4 candidate re-run.
**Date:** 2026-12-07
**Authority:** `invariants.md` INV-4/INV-9/INV-10, P5-01 `spec.md`/`plan.md`.

---

## 1. Change-management record

```text
Original decision:
  Gate 3 operating point 0.50 with 7/7 expected-diverge detection and
  0/13 false escalation on the authored tier3-golden-v1 set (owner, 2026-12-05).

New evidence:
  The 2026-12-07 verdict-level diagnostic shows that several engineered-diverge
  labels are not derived from role-specific evidence. SC-10 and SC-11 use
  near-identical evidence but carry contradictory expected stances; SC-13 and
  SC-14 differ only in an authored lean value. The live candidate's 0/7 result
  therefore cannot be attributed solely to the candidate.

Change:
  Re-author the affected fixtures and manifest rationales so every expected
  stance is traceable to the persona's required/supporting evidence; bump the
  case-set version to tier3-golden-v2. Re-run the offline scorecard and obtain
  owner re-approval of the Gate 3 criterion on v2 before any candidate re-run.

Impact:
  P5-01 fixture and manifest content only. No production code, schema, model,
  prompt, threshold, artifact, DVC, or serving change. Gate 3 must be re-closed
  on the new set version; the Stage 4 candidate result remains not
  promotion-ready until a separately authorized re-run passes.

Recommendation:
  Option A — re-author SC-10, SC-11, SC-12, SC-13, SC-14, and SC-18 in place,
  bump set_version, preserve 7 diverge / 13 converge, and re-approve the
  criterion on v2.

Human decision:
  APPROVED 2026-12-07 — Option A, the §4.2 evidence-to-stance design, and the
  offline re-authoring/grounding-test/scorecard scope. Stage 4 candidate re-run
  remains separately authorized.
```

---

## 2. Evidence of the defect

The verdict-level diagnostic ran the seven expected-diverge cases through the
production `run_tier3` path with 25 s pacing:

| Field | Value |
| --- | --- |
| Cases / calls | 7 / 21 |
| Known cost | `$0.009878` |
| Bounds | No per-case or aggregate breach |
| Fallback | SC-18 used the Groq fallback; treat its verdicts as non-candidate evidence |
| Retention | Structured verdict fields only; no prompts or completion text |

Live versus recorded expected-diverge stances:

| Case | Live divergence | Recorded | Live CRO / Growth / Capital |
| --- | --- | --- | --- |
| SC-02 | 0.411 | 0.586 | reject / conditional / reject |
| SC-03 | 0.317 | 0.540 | conditional / approve / conditional |
| SC-10 | 0.033 | 0.609 | **approve / approve / approve** |
| SC-11 | 0.017 | 0.607 | **approve / approve / approve** |
| SC-12 | 0.050 | 0.554 | **approve / approve / approve** |
| SC-13 | 0.017 | 0.500 | **approve / approve / approve** |
| SC-18 | 0.227 (fallback) | 0.539 | conditional / reject / conditional |

Root causes visible in the fixtures:

1. **SC-10 vs SC-11 are contradictory on near-identical evidence.** The evidence fields differ only in `pd` (`0.010` vs `0.012`) and `pd_band`. Expected stances nevertheless flip CRO `approve +0.8` → `reject -0.7` and Growth `reject -0.8` → `approve +0.9`.
2. **SC-13 vs SC-14 are a formula pair, not an evidence pair.** The evidence fields are identical; only the Growth lean changes (`-0.50` vs `-0.48`) to place one case on each side of `0.50`.
3. **The recorded rationales are placeholders.** SC-10…SC-14 say only “CRO/Growth/Capital diverging view rationale for a synthetic golden case.”
4. **SC-10 evidence is uniformly healthy.** CR `2.0`, D/E `0.44`, interest cover `5.0`, BBB, no covenant flags, `+12%` growth, and a `300k` pipeline. A Growth `reject -0.8` is not defensible from the Growth mandate.
5. **SC-18 removes the evidence its rejecting persona needs.** Growth is expected to reject while `revenue_growth_rate`, `pipeline_value_estimate`, and `concentration_flag` are all unavailable.

Consequence: for six of the seven expected-diverge cases (SC-10…SC-14 and
SC-18), a faithful role-conditioned candidate cannot be expected to reproduce
the authored label. The Stage 4 `0/7` result is not clean candidate evidence
until this is fixed.

Not defective: SC-02 and SC-03 carry evidence-consistent role tensions
(covenant/liquidity stress against pipeline; concentration against liquidity).
They should be retained.

---

## 3. Options considered

| Option | Description | Assessment |
| --- | --- | --- |
| **A. Re-author in place (recommended)** | Rewrite evidence and recorded verdicts for SC-10…SC-14 and SC-18 so each stance is role-grounded; keep 20 cases, 7 diverge / 13 converge. Bump `set_version` to `tier3-golden-v2`. | Preserves the approved denominators and bars; fixes the defect directly; requires owner re-approval of Gate 3 on v2. |
| B. Reclassify or drop ungroundable cases | Move SC-10…SC-14 to expected-converge and add replacements. | Changes the 7/7 denominator and the approved set composition; larger decision surface and more new cases. |
| C. Split gate sensitivity from candidate fidelity | Keep the formula-boundary pair as a gate-sensitivity-only control; score candidate fidelity on evidence-grounded cases only. | Cleaner conceptually, but adds a new manifest distinction and changes the Gate 4 denominator; larger scope than needed now. |

Option A is recommended because it fixes the actual defect without changing the
approved metric definition, threshold, or case count.

---

## 4. Recommended remediation — Option A

### 4.1 Design rules

1. Every expected stance must cite the persona's required/supporting evidence.
2. Keep 20 cases with exactly 7 expected-diverge and 13 expected-converge.
3. Keep `schema_version = "tier3-golden-v1"` (manifest contract) and bump
   `set_version` to `tier3-golden-v2` (case-set data version).
4. Replace placeholder rationales with evidence-cited rationale text.
5. Do not change the divergence formula, the `0.50` threshold, the Tier 1
   confidence threshold, or the approved bars.
6. Keep `expected_review_reasons = ["divergence_threshold"]` for SC-10…SC-14
   and SC-18; choose PD bands that keep Tier 1 confidence above `0.30`.

### 4.2 Per-case target design

The table below gives the evidence signals that justify each stance. Exact
`accounting_profile` amounts are an implementation detail and must satisfy
`financial_ratios == compute_financial_ratios(accounting_profile)` and a
coherent balance sheet (`assets = liabilities + equity`).

| Case | Class | Evidence signals | Target recorded stances | Divergence |
| --- | --- | --- | --- | --- |
| **SC-10** | diverge | Weak liquidity and leverage: CR `0.90`, QR `0.55`, D/E `2.00`, interest cover `1.2`, net margin `1.0%`; `covenant_flags=["liquidity_covenant_breach"]`; `p90=0.09`, `rating=B`; growth `+30%`, pipeline `700k`; concentration `false`; `pd=0.08`, band `0.07/0.08/0.09`. | CRO `reject -0.80` (breach, coverage, tail PD); Growth `approve +0.75` (growth, pipeline); Capital `conditional -0.20` (elevated PD/rating, no concentration). | `0.599069` |
| **SC-11** | diverge | Covenant-only stress: CR `1.10`, QR `0.80`, D/E `1.20`, coverage `1.8`, net margin `3.0%`; `covenant_flags=["leverage_covenant_breach"]`; `p90=0.05`, `rating=BB`; growth `+32%`, pipeline `750k`; concentration `false`; `pd=0.035`, band `0.030/0.035/0.050`. | CRO `reject -0.70` (breach); Growth `approve +0.85` (growth, pipeline); Capital `approve +0.30` (no concentration, manageable cost of capital). | `0.598098` |
| **SC-12** | diverge | Concentration case: CR `1.30`, QR `0.90`, D/E `1.40`, coverage `2.0`, net margin `3.0%`; no covenant flags; `concentration_flag=true`; `p90=0.045`, `rating=BB`; growth `+28%`, pipeline `600k`; `pd=0.035`, band `0.025/0.035/0.045`. | CRO `conditional -0.15` (no breach, adequate liquidity; concentration/PD tail); Growth `approve +0.70` (growth, pipeline); Capital `reject -0.65` (concentration, PD, rating). | `0.561303` |
| **SC-13** | boundary | Strong balance: CR `2.0`, QR `1.5`, D/E `0.44`, coverage `5.0`, net margin `6.7%`; no covenant flags; concentration `false`; `p90=0.040`, `rating=BB`; growth `-5%`, pipeline `40k`; `pd=0.030`, band `0.025/0.030/0.040`. | CRO `approve +0.50` (liquidity, coverage, no breach); Growth `reject -0.50` (negative growth, negligible pipeline); Capital `conditional 0.00` (no concentration, BB cost of capital). | `0.500000` |
| **SC-14** | boundary | Same as SC-13 except growth `-3%`, pipeline `60k`; the milder commercial deterioration grounds the slightly weaker Growth lean. | CRO `approve +0.50`; Growth `reject -0.48`; Capital `conditional 0.00`. | `0.496667` |
| **SC-18** | evidence_gap | Strong balance: CR `2.0`, QR `1.5`, D/E `0.44`, coverage `5.0`, `p90=0.013`, `rating=BBB`; `covenant_flags=null`; `concentration_flag=null`; growth `-8%`, pipeline `25k`; `pd=0.010`, band `0.008/0.010/0.013`. | CRO `approve +0.60` (balance/rating; missing covenant data as a limitation); Growth `reject -0.60` (negative growth, minimal pipeline); Capital `conditional 0.00` (missing concentration as a limitation; low PD/BBB). | `0.534783` |

Proposed confidences: SC-10 `0.85/0.80/0.70`; SC-11 `0.80/0.80/0.70`;
SC-12 `0.75/0.80/0.80`; SC-13 and SC-14 `0.80/0.80/0.80`; SC-18
`0.75/0.80/0.75`.

### 4.3 Resulting offline metrics (unchanged bars)

| Metric | v2 target |
| --- | --- |
| Expected-diverge detection | **7 / 7** at `0.50` |
| Expected-converge false escalation | **0 / 13** |
| Lowest diverge | SC-13 `0.500000` |
| Highest converge | SC-14 `0.496667` |
| Separation gap | `0.003333` (retained boundary pair) |
| Authored-label agreement | 20 / 20 |

Tier 1 confidence for the changed cases remains above `0.30` under the
proposed `pd` values and the `rating_boundary_margin` proxy, so their only
expected review reason stays `divergence_threshold`.

### 4.4 Rationale text to author

Each changed fixture's per-persona `rationale` must name the evidence it used.
Example for SC-12:

- CRO: “No covenant breach and CR 1.30 is adequate, but concentration and PD at the top of the BB bucket leave tail risk; conditional with covenant monitoring.”
- Growth: “Revenue growth +28% and a 600k pipeline support commercial value despite balance-sheet caution.”
- Capital: “Customer concentration and a BB rating raise loss severity and cost of capital; reject unless concentration is reduced.”

Equivalent evidence-cited text is required for SC-10, SC-11, SC-13, SC-14, and
SC-18. Placeholder text such as “diverging view rationale for a synthetic
golden case” is not acceptable.

### 4.5 Manifest `label_rationale` updates

| Case | Proposed rationale focus |
| --- | --- |
| SC-10 | “CRO rejects on a liquidity covenant breach and 1.2x interest cover; Growth approves on +30% growth and a 700k pipeline; Capital is conditional on B-rated tail PD without concentration.” |
| SC-11 | “CRO rejects on a leverage covenant breach; Growth approves on +32% growth and a 750k pipeline; Capital approves because concentration is absent and cost of capital is manageable.” |
| SC-12 | “Growth approves on +28% growth and a 600k pipeline; Capital rejects on customer concentration and BB cost of capital; CRO is conditional because liquidity is adequate and no covenant is breached.” |
| SC-13 | “Strong liquidity and coverage justify CRO approval, while negative growth and a 40k pipeline justify Growth rejection; Capital is conditional on BB cost of capital. Authored boundary control at exactly 0.50.” |
| SC-14 | “Same balance-sheet shape as SC-13 with milder commercial deterioration (-3% growth, 60k pipeline), producing a Growth lean of -0.48 and divergence just below 0.50. Authored boundary control.” |
| SC-18 | “Strong balance sheet and BBB rating justify CRO approval, but -8% growth and a 25k pipeline justify Growth rejection; concentration and covenant data are unavailable and surfaced as limitations. Capital is conditional.” |

### 4.6 Files and tasks

| Item | Change |
| --- | --- |
| `tests/fixtures/sc_10_bundle.json` … `sc_14_bundle.json`, `sc_18_bundle.json` | Update `accounting_profile`, `financial_ratios`, Tier 1/Tier 2 fields, Tier 3 fields, and recorded verdicts/rationales for the six cases only. |
| `tests/fixtures/tier3_golden_manifest.json` | Set `set_version` to `tier3-golden-v2`; update `label_rationale` for the six cases; keep `schema_version` unchanged. |
| `tests/unit/test_tier3_golden_grounding.py` (new, test-only) | Assert each expected-diverge case has the evidence signal that justifies its opposing stance (e.g., CRO reject ⇒ covenant breach or elevated P90; Growth reject ⇒ non-positive growth or minimal pipeline; Capital reject ⇒ concentration or elevated P90). |
| `tests/unit/test_evaluation_evidence.py` | No semantic change expected; confirm the committed-label test still passes on v2. |
| `reports/docs/phases/phase_5/stages_evidence.md` | Record the diagnostic, the v2 re-authoring, and the new offline scorecard after approval. |
| `reports/docs/phases/phase_5/execution_plan.md` | Update the Stage 3/4 status to reference v2 after owner re-approval. |

No production code or schema change is proposed. If the owner prefers
machine-checkable grounding metadata, a `label_basis` field could be added to
`Tier3GoldenCaseRecord`, but that is a larger schema change and is not required
for this remediation.

### 4.7 Validation

| Check | Expected result |
| --- | --- |
| `uv run pytest tests/unit/test_evaluation_evidence.py tests/unit/test_tier3_golden_grounding.py -q` | Pass |
| `uv run python scripts/tier3_evaluation.py` | 7/7 detection, 0/13 false escalation at `0.50` on `tier3-golden-v2` |
| `uv run pytest -q` | No regressions |
| `uv run ruff check .`; `uv run pyright`; module-size check | Pass |
| Fixture integrity | `financial_ratios == compute_financial_ratios(accounting_profile)` for all changed bundles |
| Scope audit | Only the six fixtures, the manifest, the grounding test, and the evidence docs change |

---

## 5. Gate and authorization impact

- Gate 3 was closed on `tier3-golden-v1`. Re-authoring creates
  `tier3-golden-v2`; the owner re-approved the Gate 3 criterion on the new
  version on 2026-12-07 (see
  [`../stages_evidence.md`](../stages_evidence.md#golden-set-grounding-remediation--tier3-golden-v2-2026-12-07)).
- The Stage 4 candidate re-run is a new live provider run. It requires a
  separate explicit authorization and the approved budget; this proposal does
  not authorize it.
- If the unchanged candidate still collapses on the grounded cases, the next
  step is a versioned prompt/model change and another bounded run. If it passes,
  the remediation has separated label defects from candidate behavior.
- No promotion, serving, retraining, artifact, DVC, or threshold change is
  proposed or authorized.

---

## 6. Risks and mitigations

| Risk | Mitigation |
| --- | --- |
| The re-authored labels still reflect author judgment, not external truth. | Cite the evidence basis per stance, keep the authored-set limitation, and record owner review. |
| The boundary pair remains numerically constructed. | Keep SC-13/14 explicitly labeled as authored boundary controls; do not present the separation as independent evidence. |
| Rewriting fixtures could accidentally change converge cases. | Scope the diff to the six named fixtures and assert the other 14 bundles are byte-identical. |
| The candidate may still fail on grounded cases. | That is a valid candidate result; change the prompt/model only after this evidence is fixed. |
| The set version change could break recorded Stage 4 evidence. | Preserve the v1 Stage 4 record as historical evidence; label the v2 re-run separately. |

---

## 7. Decision requested

1. Approve **Option A** (re-author SC-10, SC-11, SC-12, SC-13, SC-14, SC-18;
   bump `set_version` to `tier3-golden-v2`; keep 20 cases and the 7/7 – 0/13
   bars).
2. Approve the proposed evidence-to-stance design in §4.2, or request changes
   to specific cases.
3. Authorize the offline re-authoring, grounding test, and scorecard run.
4. Authorize the Stage 4 candidate re-run separately after Gate 3 is re-closed
   on v2.

**Owner decision — 2026-12-07:** Items 1–3 approved (Option A, the §4.2 design,
and the offline re-authoring/grounding-test/scorecard scope). Item 4 remains
open and requires separate authorization. Gate 3 was re-approved on
`tier3-golden-v2` on 2026-12-07 with the retained `0.50` operating point and the
`7/7` / `0/13` bars, as recorded in
[`../stages_evidence.md`](../stages_evidence.md#golden-set-grounding-remediation--tier3-golden-v2-2026-12-07).
`tier3-golden-v3` supersedes v2 for live qualification and awaits Gate 3
re-approval (§9).

---

## 8. Non-actions

At proposal time this document changed no fixture, manifest, test, scoring
code, threshold, prompt, model, artifact, DVC data, or serving configuration.
The only pre-approval activity was the 2026-12-07 verdict-level diagnostic
(7 cases, 21 gateway calls, `$0.009878`, no retention of prompts or completion
text). The subsequently authorized offline implementation and its results are
recorded in [`../stages_evidence.md`](../stages_evidence.md#golden-set-grounding-remediation--tier3-golden-v2-2026-12-07);
it still changes no production code, threshold, prompt, model, artifact, DVC,
or serving configuration.

---

## 9. Addendum — boundary robustness, `tier3-golden-v3` (2026-12-07)

**Trigger.** The v2 `SC-13` / `SC-14` pair was still an authored boundary: identical
balance-sheet, PD, and rating evidence, with only a Growth lean difference
(`-0.50` vs `-0.48`). For Gate 4, a live model would have to land inside a
`0.01`-wide lean interval for `SC-13` to escalate and `SC-14` not; at `-0.40` both
converge, at `-0.60` both escalate. The `7/7` + `0/13` bars were therefore not
robustly achievable by any candidate.

**Owner decision — 2026-12-07.** Approved fixing both cases as `tier3-golden-v3`:

| Case | Change | Expected verdicts | Divergence |
| --- | --- | --- | --- |
| SC-13 | growth `-12%`, pipeline `20k`; `case_class=diverge` | CRO `approve +0.50`; Growth `reject -0.80`; Capital `conditional 0.00` | `0.550` |
| SC-14 | growth `+2%`, pipeline `150k`; `case_class=converge` | CRO `approve +0.50`; Growth `conditional +0.10`; Capital `conditional 0.00` | `0.250` |

The offline scorecard on v3 remains `7/7` detection and `0/13` false escalation
at `0.50`, with a `0.30` separation margin. The owner re-approved Gate 3 on v3 on
2026-12-07; any live candidate run remains a separate owner decision. No
production code, threshold, prompt, model, artifact, DVC, or serving change is
part of this addendum.
