# ACRAS Operations Runbook

**Author:** Sebastián Garrido Arévalo · **Date:** 2026-12-18 · **Status:** Active — Phase 7 Stage 2 (D7-04) · **Scope:** single-instance demo / portfolio deployment

This runbook covers the minimum needed to run and verify ACRAS: environment setup, starting Tier 1 and the dashboard, running an offline-replay sample assessment, reconstructing a stored audit record, reading the governance disclosures, and knowing the current limitations. Production deployment, multi-tenancy, and cloud provisioning are explicitly out of scope.

---

## 1. Environment Setup

**Prerequisites:** Python 3.12, [uv](https://github.com/astral-sh/uv), Git. Docker is optional (Tier 1 image).

```bash
git clone https://github.com/SebastianGarrido2790/ACRAS.git
cd ACRAS
uv sync --frozen
```

- The frozen model bundle `artifacts/promoted_model_bundle.joblib` is required for Tier 1 scoring. It is gitignored; a clean clone must obtain it or export it from the gated training/promotion path (INV-3). If it is absent, `/health` reports degraded (`503`) and scoring fails closed.
- **Offline replay needs no provider keys.**
- For `live_gateway` execution, export provider keys in the process environment; `.env` files are not loaded automatically (`.env.example` documents variable names):

```bash
# bash / zsh
export GEMINI_API_KEY="..."
export GROQ_API_KEY="..."
```

```powershell
# PowerShell
$env:GEMINI_API_KEY = "..."
$env:GROQ_API_KEY = "..."
```

- Never commit keys or place them in tracked files. Audit database default: `artifacts/audit/acras_audit.db` (gitignored); override with `--db <path>` (must appear before the subcommand) or the `ACRAS_AUDIT_DB` environment variable.

---

## 2. Start Tier 1 (Frozen ML Serving)

Local:

```bash
uv run uvicorn src.tier1_ml.app:app --host 0.0.0.0 --port 8000
```

Container (optional):

```bash
docker build -t acras-tier1:latest .
docker run --rm -p 8000:8000 acras-tier1:latest
```

- Verify: `GET http://localhost:8000/health` returns `200` (model metadata) or `503` when degraded; `POST /predict` returns calibrated PD and credit rating for a valid 94-feature request.
- The image is lean: training dependencies, MLflow, `jinja2`, and `src.dashboard` are absent (ADR-010 / ADR-022). The bundle is copied into the image at build time.
- The dashboard uses an **in-process Tier 1 scorer** by default, so Tier 1 does not need to be running separately for dashboard assessments. An HTTP adapter (`HttpTier1Scorer`, `ACRAS_TIER1_URL`) is available for separate-service setups.

---

## 3. Start the Dashboard

```bash
uv run uvicorn src.dashboard.app:app --host 127.0.0.1 --port 8080
```

- Open `http://127.0.0.1:8080`. The HTML dashboard and JSON API (`/api/v1/...`) run in one FastAPI app.
- Verify readiness: `GET http://127.0.0.1:8080/health` returns `200` when the audit store and Tier 1 scorer are ready, `503` when degraded; the payload includes `run_count` and the governance disclosure without exposing secrets.
- The app is a single-instance demo surface with no authentication or RBAC (out of scope).
- Container alternative: `docker build -f Dockerfile.dashboard -t acras-dashboard:latest .` then `docker run --rm -p 8080:8080 acras-dashboard:latest`. Full-stack `docker compose up` starts both `tier1` and `dashboard` (dashboard depends on healthy Tier 1 and persists the audit DB to `./artifacts/audit/` on the host); the dashboard scores in-process, so the Tier 1 container is a companion service rather than a runtime dependency. If host port `8000` is already bound by another project, override the Tier 1 host port (e.g. `18000:8000`) for local validation.
- **One-click Windows launcher:** double-click `launch_app.bat` (or `.\launch_app.bat` in PowerShell) in the repo root — it verifies the model bundle and Docker, starts Docker Desktop if needed, refuses a foreign process on `8080` (Tier 1 falls back to host port `18000` when `8000` is busy), runs `docker compose up -d --build`, waits for dashboard health, and opens `http://127.0.0.1:8080`. Re-running it after code edits rebuilds/recreates the containers with the latest source (image layers are cached, so unchanged layers are reused) — a browser refresh alone cannot show code changes, because `src/` is baked into the images, not bind-mounted. Stop with `docker compose down`.

---

## 4. Run a Sample Assessment (Offline Replay)

Offline replay runs real Tier 1 scoring, Tier 2 simulation, Tier 3 convergence/escalation/report logic, and audit persistence; only persona completions are scripted from checked-in verdicts. Every replay result carries the `OFFLINE REPLAY - NOT LIVE LLM INFERENCE` badge and records `execution_mode=offline_replay`.

### 4.1 Dashboard (recommended, no keys)

1. Start the dashboard (Section 3).
2. On **New assessment**, select a checked-in preset:
   - `sme-manufacturing-stable` — happy path (`success`, no escalation)
   - `sme-retail-stressed` — engineered divergence/HITL (`escalate`)
3. Choose execution mode `offline_replay` and submit.

### 4.2 API (headless replay path verified in Phase 7 Stage 1)

`POST http://127.0.0.1:8080/api/v1/assessments` with a JSON body that exactly matches a checked-in preset plus `"execution_mode": "offline_replay"` (the preset's `profile` object is in `src/assessment/sample_profiles.json`). Response is `201` with `run_id`, `status`, `human_review_required`, `execution_mode`, `report_sha256`, `report`, and `governance`.

- A modified `offline_replay` profile is rejected with `422 replay_profile_rejected` before any Tier 1 work; only unmodified checked-in presets replay.
- Expected outcome evidence (stable values, run IDs are generated per submission):

| Preset | Status | Human review | Divergence (threshold `0.50`) | Escalation reasons | `report_sha256` |
| --- | --- | --- | --- | --- | --- |
| `sme-manufacturing-stable` | `success` | `false` | `0.016528` | none | `a8fa1e71649a72553c4cfd74c7f172ec07500b6598b4de20e8556d2c2412a8e6` |
| `sme-retail-stressed` | `escalate` | `true` | `0.666667` | `divergence_threshold`, `tier1_confidence_below_threshold` | `5dfe3b44db17457f570f37e1875a0669c7e53cf0872c3026d23aba6bc93623dd` |

### 4.3 CLI paths and known defect

```bash
# Live-gateway assessment (requires provider keys; INV-6 routes through the gateway)
uv run python -m src.assessment.cli --db artifacts/audit/acras_audit.db assess sme-manufacturing-stable --mode live_gateway
```

- Without provider keys, a `live_gateway` assessment persists an `incomplete` record with `human_review_required=true` and no report; it never fabricates verdicts.
- **Known defect (Phase 7 Stage 1 finding):** the standalone CLI `assess --mode offline_replay` is not wired to the replay gateway. It builds `GatewayService` regardless of mode, so without keys it returns exit `0` with `status: incomplete` and `human_review_required: True`, while still recording `execution_mode: offline_replay`. Use the dashboard/API replay path above. The defect is tracked for the Stage 5 Post-Implementation Review / remediation; no code change was made in Stage 2.

---

## 5. Verify a Stored Audit Record

List runs (newest first; optional `--status success|escalate|incomplete`):

```bash
uv run python -m src.assessment.cli --db artifacts/audit/acras_audit.db list
```

Reconstruct a stored report from its record alone — no re-run of Tier 1, Tier 2, Tier 3, or provider calls:

```bash
uv run python -m src.assessment.cli --db artifacts/audit/acras_audit.db reconstruct <run_id>
```

- Each read verifies the stored record digest (`record_sha256`); reconstruction rebuilds the Markdown from the stored record and verifies `report_sha256`.
- For an `incomplete` run (no report), the CLI prints `run <run_id> is incomplete; no report exists.` and exits `0`.
- On a tampered/corrupt record the CLI exits `1`, prints the error to stderr (e.g. `error: record digest mismatch for run '<run_id>'; stored data was tampered.`), and emits **nothing** to stdout — no unverified report is returned.
- API equivalents: `GET /api/v1/runs/{run_id}`, `GET /api/v1/runs/{run_id}/trace`, `GET /api/v1/runs/{run_id}/reconstruct` (`verified: true`, `report_sha256`); integrity/reconstruction mismatches return `422`, unknown runs `404`.
- The audit store is append-only (SQLite WAL, `BEFORE UPDATE/DELETE` abort triggers, SHA-256 verification on read).
- **Windows note:** redirected CLI stdout uses the console encoding and CRLF line endings, so raw bytes can differ from the stored UTF-8 Markdown. Set `PYTHONUTF8=1` (PowerShell: `$env:PYTHONUTF8=1`) and normalize the trailing newline/line endings when comparing hashes, or use the API/direct `reconstruct_report` output. The reconstructed data is exact; this is presentation formatting only.

---

## 6. Governance Disclosures

Every dashboard page and API summary carries these disclosures; they are not optional UX copy.

| Disclosure | Meaning |
| --- | --- |
| **A-04 / Tier 1 calibration** | Frozen XGBoost + isotonic model: held-out test Brier `0.020766`, ROC-AUC `0.9595`. The conservative cross-validated Brier `0.022884` is disclosed alongside; the test figure is selection-optimistic. The A-04 retain/no-retrain decision stands; no independent final calibration claim is made. See [`../evaluations/tier1_calibration_disclosure.md`](../evaluations/tier1_calibration_disclosure.md). |
| **Gate 4 — NOT passed** | Tier 3 `tier3-prompts-v2` is not promotion-ready: the offline `tier3-golden-v3` scorecard shows the divergence-gate mechanism (`7/7` expected-diverge detection, `0/13` false escalation at `0.50`), but the 2026-12-08 paced live run detected `5/7` with fallback on `14/20` and no clean primary-only run is achievable on free-tier credentials. Thresholds remain `provisional-phase5` and must not be presented as validated. Re-opening Gate 4 requires separate owner authorization. |
| **INV-10 — human authority** | Decision support only. ACRAS never auto-approves a loan; a human credit authority reviews every outcome and retains the final decision. No API/record field represents approval; `success` is a convergence state, not loan approval. Escalated or incomplete outcomes route to human review. |
| **Execution-mode badge** | `offline_replay` results are badged `OFFLINE REPLAY - NOT LIVE LLM INFERENCE`; `live_gateway` results are badged `LIVE GATEWAY`. |
| **D6-05a — live pacing** | `call_delay_s` is bounded `0.0–5.0 s` and defaults to `0.0` (concurrent fan-out, 60 s report ceiling, ≤ 6 gateway calls, ≤ 1,024 tokens/persona). Live interactive latency under free-tier load remains **unmeasured** because no provider keys were available; the `0.0` default stands. |

---

## 7. Known Limitations

- **Gate 4 is not passed.** No promotion-ready live Tier 3 candidate exists; no Tier 3 promotion may be claimed from the offline scorecard.
- **Live pacing is unmeasured (`D6-05a`).** The concurrent `call_delay_s=0.0` default is retained.
- **DVC clean-clone is unverified.** The GX data-contract non-mutation test runs offline/CI and the DVC graph is defined, but `dvc repro` from a clean clone has not been verified: the local remote (`../acras_dvc_remote`) is absent and no locked pipeline artifact/dataset is available in a clean checkout. Dataset re-acquisition (`dvc pull`) and ADR-011 checksum verification are required before any training run; the exception path is documented in [`dvc_remote_exception.md`](dvc_remote_exception.md).
- **`main` is protected since 2026-12-18 (D7-02 Option 1).** CI requires all three status checks before merging — `Code Quality & Module Size`, `Test Suite & Adversarial Gate`, and `Docker Build Verification & Container Tests` — with `enforce_admins` enabled. Direct pushes may still be possible without a PR requirement; merges should only land after all three checks pass.
- **Standalone CLI offline replay is defective.** Use the dashboard/API replay path (Section 4.3).
- **Dashboard containerization is delivered (Phase 7 Stage 4, D7-03)** via `Dockerfile.dashboard` + Compose `dashboard` service; the lean Tier 1 image (`Dockerfile`) is unchanged and still excludes `jinja2` / `src.dashboard.app` at the dependency level.
- **Demo-scale only.** Single-instance SQLite store (single writer), no authentication/RBAC, no core-banking integration, no portfolio-level analytics. The promoted bundle is gitignored and must be present locally.
- **Dark-theme contrast polish pending.** A1 dark mode has known low-contrast spots (headings/guide text); light theme is unaffected and remains the default.
- **Live provider submit not exercised end-to-end in CI environments without keys** (M2 wiring is covered by scripted-gateway tests; exercise with real credentials when available).
- **PD epsilon floor (Phase 9, ADR-038):** the simulation input is floored at 0.01% (and capped at 99.99%) so safest/riskyest-end companies show a micro-spread instead of an all-zero/all-one band. The scored PD itself is never altered. Records written before Phase 9 keep their original bands and charts (recomputed floor-disabled); the trace chart note states which applied.

---

## 8. Customization (Phase 8)

**Browser-local display preferences (never sent to the server):**

- Header **Display** panel: theme (light/dark), font size, table density, number format (decimals vs percentages) — persisted in `localStorage` key `acras.ui.prefs.v1`.
- Report page: persona lens (All/CRO/Growth/Capital) and expand-sections default — same prefs key.
- Queue: search + sort, and named saved views in `acras.ui.queueViews.v1`.

These affect rendering only. Audit records, scores, and escalation outcomes are identical regardless of these settings.

**Governed execution profiles (real-portfolio controls, ADR-037):**

- The assessment form offers a **threshold profile** (`standard` 0.50 default / `strict` 0.35 / `lenient` 0.65) and a **scoring model preset** (certified promoted bundles only), live mode only; offline replay locks them to defaults.
- The effective profile/preset/threshold are **stamped into every audit record** (`VersionManifest`). Non-default runs show a banner on the report, trace, and PDF pages. To answer “would Standard have decided differently?”, compare the stamped threshold against the recorded divergence in the trace.
- Startup validation (`validate_execution_profiles`) refuses to serve if any registered bundle is missing or its metrics disagree with the registry (`/health` degraded) — there is no fallback to an unvalidated model.
- Changing the set of profiles/models requires editing the `execution_profiles` registry in `params.yaml` and restarting — by design.

**Monitoring:**

- Trace page: recorded execution trace (parallel persona lanes from stored attempt latencies) and the Monte Carlo distribution chart, recomputed from the stored PD + seed with a stored-band cross-check.
- Live submissions stream stage-boundary progress over SSE (`?stream=true`); the persisted audit record is always the truth, and streaming never alters outcomes.

---

## 9. Related Documents

- [Architecture & Engineering Blueprint](../architecture/blueprint.md) · [System Design & ADRs](../architecture/system_design.md)
- [Tier 1 Calibration Disclosure](../evaluations/tier1_calibration_disclosure.md)
- [Challenges & Solutions Guide](challenges_and_solutions_guide.md)
- [Phase 7 Stage Evidence](../phases/phase_7/stages_evidence.md)
- [Phase 8 Stage Evidence](../phases/phase_8/stages_evidence.md)
- [Phase 9 Stage Evidence](../phases/phase_9/stages_evidence.md)
