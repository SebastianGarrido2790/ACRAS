# ACRAS: Agentic Credit Risk & Analysis System

[![Python 3.12](https://img.shields.io/badge/python-3.12-blue.svg)](https://www.python.org/downloads/)
[![Package Manager: uv](https://img.shields.io/badge/uv-fast%20packaging-purple.svg)](https://github.com/astral-sh/uv)
[![Orchestration: LangGraph](https://img.shields.io/badge/orchestration-LangGraph-orange.svg)](https://github.com/langchain-ai/langgraph)
[![Data Governance: DVC + GX](https://img.shields.io/badge/governance-DVC%20%2B%20Great%20Expectations-blueviolet.svg)](https://dvc.org/)
[![License: MIT](https://img.shields.io/badge/license-MIT-lightgrey.svg)](LICENSE.txt)

> **ACRAS** assesses Small and Medium-sized Enterprise (SME) credit risk by fusing a calibrated, frozen machine learning model with a parallel multi-agent interpretation layer. It generates an auditable executive risk report—with authentic credit-committee disagreement explicitly surfaced and quantified—in minutes instead of days, supporting Risk Managers and Credit Committees in making defensible decisions.

---

## 📌 Table of Contents

- [Problem Framing & Value Proposition](#-problem-framing--value-proposition)
- [System Architecture (3-Tier Hybrid)](#-system-architecture-3-tier-hybrid)
- [Key Features & Non-Negotiable Invariants](#-key-features--non-negotiable-invariants)
- [Technology Stack](#-technology-stack)
- [Project Structure](#-project-structure)
- [Documentation Index](#-documentation-index)
- [Getting Started](#-getting-started)
- [Development Workflow & Commands](#-development-workflow--commands)
- [License & Authors](#-license--authors)

---

## 🎯 Problem Framing & Value Proposition

Traditional SME credit underwriting suffers from a structural tradeoff between speed and defensibility:
- **Speed Bottleneck:** Manual underwriting takes 5–10 business days as analysts sequentially pull financials, compute ratios, and draft narrative memos.
- **Explainability Gap:** A point-estimate Probability of Default (PD) from an ML model lacks committee-level reasoning and cannot articulate *why* a marginal deal should be approved or declined.
- **Consensus Bias:** Naive LLM summarizers collapse internal tensions, artificially smoothing over the genuine conflict between risk mitigation, commercial growth, and cost of capital.

**ACRAS solves this by:**
1. **Accelerating Underwriting:** Compresses standard evaluation turnaround from 5–10 days to **under 15 minutes**.
2. **Expanding to Risk Distributions:** Replaces point-estimate PDs with vectorized **Monte Carlo simulations (P10/P50/P90 default-probability bands)**; loss bands are deferred until LGD/EAD are in scope.
3. **Simulating a Committee with Genuine Disagreement:** Parallel persona agents (CRO, Growth Director, Capital Allocation Director) evaluate the same typed evidence bundle independently and compute a deterministic **Divergence Score**.
4. **Enforcing Strict Governance & HITL:** Automatically routes high-divergence or low-confidence files to **Human-in-the-Loop (HITL)** review. No loan is ever auto-approved.

---

## 🏛 System Architecture (3-Tier Hybrid)

ACRAS follows the **Deterministic Core / Probabilistic Shell** architectural axiom: calculations are deterministic, immutable, and strictly validated; LLMs are utilized strictly for role-conditioned interpretation.

```
                           ┌─────────────────────────────┐
                           │      Company Profile        │
                           │   (Financials & Metadata)   │
                           └──────────────┬──────────────┘
                                          │
                                          ▼
     ┌────────────────────────────────────────────────────────────────────────┐
     │ TIER 1: FROZEN ML CORE (Deterministic)                                 │
     │ - Promoted Model: XGBoost (Unweighted, Isotonic Calibration) [ADR-027] │
     │ - Shared Yeo-Johnson Skew Preprocessing (94 Canonical Features)        │
     │ - Dual Release Gate (INV-3 / FR12): Brier = 0.020766, ROC-AUC = 0.9595 │
     │ - Produces Calibrated PD & Discrete Credit Rating (AAA to CCC/C)       │
     │ - Served via Lean FastAPI Microservice (Zero MLflow Runtime Dep)       │
     └────────────────────────────────────┬───────────────────────────────────┘
                                          │
                                          ▼
     ┌────────────────────────────────────────────────────────────────────────┐
      │ TIER 2: MONTE CARLO ENGINE (Deterministic) ✅ Complete                  │
      │ - Vectorized Simulation (NumPy, N ≥ 10,000 iterations, P95 ≈ 1.2ms)    │
      │ - Computes Default-Probability Distributions (P10 / P50 / P90 Bands)   │
      │ - Vasicek Benchmark Gate + Cholesky Shocks + Schema v1 (ADR-028–033)   │
     └────────────────────────────────────┬───────────────────────────────────┘
                                          │
                                          ▼
     ┌────────────────────────────────────────────────────────────────────────┐
     │ STRUCTURED EVIDENCE BUNDLE (Pydantic Contract Schema v1/v2)            │
     │ - PD + Monte Carlo Bands + Rating (AAA–CCC) + Financial Ratios         │
     └────────────────────────────────────┬───────────────────────────────────┘
                                          │
                                          ▼
     ┌────────────────────────────────────────────────────────────────────────┐
     │ LLM GATEWAY (Circuit Breaker + Provider Fallback)                      │
     └─────────────┬──────────────────────┬──────────────────────┬────────────┘
                   │                      │                      │
                   ▼                      ▼                      ▼
     ┌────────────────────────┐ ┌───────────────────┐ ┌───────────────────────┐
     │ CRO PERSONA NODE       │ │ GROWTH DIRECTOR   │ │ CFO / CAPITAL DIR.    │
     │ Focus: Downside risk,  │ │ Focus: Revenue,   │ │ Focus: Capital cost,  │
     │ P90 PD, covenants      │ │ client lifetime   │ │ hurdle rates, ROE     │
     └─────────────┬──────────┘ └─────────┬─────────┘ └──────────┬────────────┘
                   │                      │                      │
                   └──────────────────────┼──────────────────────┘
                                          │
                                          ▼
     ┌────────────────────────────────────────────────────────────────────────┐
     │ CONVERGENCE NODE (Evaluator)                                           │
     │ - Computes Deterministic Divergence Score across Persona Verdicts      │
     │ - Validates schema integrity and evidence grounding                    │
     └────────────────────────────────────┬───────────────────────────────────┘
                                          │
                          ┌───────────────┴───────────────┐
                          │                               │
                [ Divergence < Threshold ]      [ Divergence ≥ Threshold ]
                          │                               │
                          ▼                               ▼
     ┌────────────────────────────┐              ┌────────────────────────────┐
     │ DECISION-READY REPORT      │              │ HUMAN-IN-THE-LOOP (HITL)   │
     │ (Executive Risk Memo)      │              │ ESCALATION FLAG            │
     └────────────────────────────┘              └────────────────────────────┘
```

---

## 🚦 Roadmap & Implementation Status

| Milestone | Scope & Deliverables | Status | Reference |
| :--- | :--- | :---: | :--- |
| **Phase 0** | **Scaffolding & Data Contracts:** uv environment, Great Expectations suite, DVC remote (6,819 rows × 96 columns pinned), pre-v0 evidence bundle schema, MLflow tracking, CI pipeline with adversarial gate tests. | **Complete** | ADR-010 to ADR-015 |
| **Phase 1** | **Tier 1 ML Core:** 94 canonical feature schema (ADR-024), shared Yeo-Johnson transform (ADR-025), zero outlier deletion (ADR-026), 12-model training benchmark, dual calibration gate (INV-3 / FR12), promoted XGBoost isotonic model (ADR-027), PD-to-rating mapping (ADR-021), lean FastAPI microservice (ADR-022 / ADR-023), hardened container image. | **Complete** | ADR-017 to ADR-027 |
| **Phase 2** | **Tier 2 Monte Carlo Engine:** Vectorized simulation (N=10,000, P95 ≈ 1.2ms), Vasicek closed-form benchmark gate, Cholesky correlated macro shocks, 7 deterministic financial ratios, in-memory Tier 1→Tier 2 service, EvidenceBundle schema v1. | **Complete** | ADR-028 to ADR-033 |
| **Phase 3** | **LLM Gateway & Circuit Breaker:** Multi-provider resilience (Gemini primary + Groq-direct `openai/gpt-oss-20b` fallback), timeout & failover state machine, per-provider `pybreaker` breakers, redacted provider events with usage/cost evidence. | **Complete** | ADR-006 / ADR-009 / ADR-034 |
| **Phase 4** | **Tier 3 Multi-Agent Personas:** Evidence contract, three isolated workers, deterministic convergence/HITL, bounded report, and in-memory trace. | **Complete (closed 2026-12-02)** | ADR-004 / ADR-005 / ADR-016 |
| **Phase 5** | **Evaluation Harness & Golden Dataset:** Automated calibration and divergence release gates, offline Tier 3 scorecard, bounded grounding qualification (no grounding gate added), and CI offline controls. | **Complete (closed 2026-12-09)** | PRD FR12–FR13 |
| **Phase 6** | **Dashboard & Trace Logging:** Interactive risk officer dashboard and JSON API, offline/audit persistence, and byte-identical report reconstruction. | **Complete (closed 2026-12-14)** | PRD FR8 |
| **Phase 7** | **Integration & Close-Out:** End-to-end acceptance validation, documentation close-out, repository hygiene, and dashboard containerization. | **Complete (closed 2026-12-19)** | PRD |

---

## 🛡 Key Features & Non-Negotiable Invariants

These are standing, enforced rules, not historical notes. A change to any invariant requires a new ADR entry that explicitly supersedes the old one; it is never a silent edit.

| ID | Invariant & Rule | Architectural Rationale (Governing Authority) |
| :--- | :--- | :--- |
| **INV-1** | **Deterministic Isolation** — The deterministic core (Tier 1 model, Tier 2 Monte Carlo engine) must never accept LLM-generated output as an input to a calculation. No exception is "helpful enough" to justify this. | Keeps calculations auditable and reproducible; an LLM cannot be allowed to steer a number. (ADR-001) |
| **INV-2** | **Typed Evidence Bundles** — All inter-tier and inter-agent data exchange flows through the single, versioned Pydantic evidence-bundle schema. No tier or agent may inject ad hoc context outside that contract. | One versioned contract makes every hand-off inspectable, testable, and evolvable. (ADR-002) |
| **INV-3** | **Dual Model Promotion Gate** — No model version may be promoted to serving unless it passes both a discrimination check (AUC/KS) and a calibration check (Brier score / reliability curve). Strong AUC alone is never sufficient grounds for promotion. | A discriminative but miscalibrated model misprices risk; both halves of the gate are mandatory. (ADR-003) |
| **INV-4** | **Deterministic Divergence** — Cross-persona divergence is measured by a deterministic function over structured `PersonaVerdict` fields (`recommendation`, `lean`, `confidence`) — never by an LLM judge scoring narrative similarity. | LLM-judged disagreement is non-reproducible; a fixed function over typed fields is auditable. (ADR-004) |
| **INV-5** | **Uniform Low Temperature** — All persona nodes run at the same low, uniform temperature. Temperature is never used as a mechanism to manufacture divergence; divergence is engineered exclusively through role-conditioned rubrics and role-specific derived fields. | Honest disagreement must come from role framing, not sampling noise — otherwise it is synthetic variance, not committee tension. (ADR-005) |
| **INV-6** | **Circuit Breaker Gateway** — Every LLM call routes through the LLM gateway's circuit breaker. Direct, ungated calls to a provider SDK anywhere in the codebase are prohibited. | Centralizes timeout, failover, and redacted-event provenance so no call escapes observability or resilience controls. (ADR-006) |
| **INV-7** | **Data Contract Enforcement** — No model training run may proceed if the Great Expectations data-contract check fails. This gate must not be bypassed, silenced, or soft-disabled for development convenience. | Garbage in, calibrated garbage out; the gate halts schema drift or invalid data before training. (ADR-007) |
| **INV-8** | **Domain-Native Persona Roles** — Persona roles remain the domain-native CRO / Growth / Capital framing. They are never renamed, relabeled, or genericized to match another portfolio project. | The framing encodes genuine credit-committee tension; generic labels compromise the divergence design. (ADR-008) |
| **INV-9** | **Mandatory HITL Routing** — Any file whose divergence score exceeds the documented threshold, or whose Tier 1 confidence falls below the documented threshold, is routed to human-in-the-loop review. The system never auto-resolves such a case silently. | High disagreement or low confidence is precisely where machine output is least trustworthy. (PRD FR8) |
| **INV-10** | **Human Authority** — The system must never auto-approve a loan. Its output is always a recommendation for a human decision-maker, regardless of confidence score. | Credit authority stays with accountable humans; the system is decision-support only. (Scoping Doc §4, §9) |

---

## 💻 Technology Stack

- **Core & Typing:** Python 3.12, Pydantic v2, Pyright / Basedpyright (Strict type coverage)
- **Dependency Management:** [uv](https://github.com/astral-sh/uv)
- **Deterministic Modeling:** scikit-learn, XGBoost, LightGBM, NumPy (Vectorized Monte Carlo)
- **Microservices & API:** FastAPI, Uvicorn
- **Agent Orchestration:** LangGraph (fan-out/fan-in graph)
- **LLM Gateway & Inference:** Google Gemini `gemini-2.5-flash` (primary) + Groq-direct `openai/gpt-oss-20b` (fallback) through a custom circuit-breaker gateway
- **MLOps & Governance:** DVC (Data Version Control), MLflow (Experiment Tracking & Model Registry), Great Expectations (Data Contracts)
- **Evaluation & Testing:** Pytest (unit, integration, container); bounded LLM-as-judge grounding qualification through the gateway
- **Containerization & CI:** Docker, Docker Compose, GitHub Actions

---

## 📂 Project Structure

```text
ACRAS/
├── src/
│   ├── tier1_ml/              # Lean FastAPI serving microservice (zero MLflow dep, ADR-010/022)
│   │   ├── app.py             # FastAPI application (/health, /predict)
│   │   ├── service.py         # Model loader & inference scoring engine
│   │   ├── schemas.py         # Thin request/response schemas with canonical feature validation (ADR-023)
│   │   └── rating.py          # Calibrated PD to discrete rating bracket mapping (ADR-021)
│   ├── tier2_simulation/      # Vectorized Monte Carlo risk distribution engine ✅ (Phase 2)
│   │   ├── engine.py          # Correlated Gaussian engine, Cholesky, Vasicek mapping (ADR-029)
│   │   ├── benchmark.py       # Closed-form analytical benchmark + tolerance gate (ADR-030)
│   │   ├── ratios.py          # Deterministic financial ratio extractor (ADR-033)
│   │   └── service.py         # In-memory Tier 1→Tier 2 orchestration service (ADR-031)
│   ├── agents/                # Multi-agent persona interpretation layer (Phase 4)
│   │   ├── prompts/           # Role-conditioned persona rubrics & system prompts
│   │   ├── tools/             # Bounded analytical tool endpoints
│   │   └── orchestration/     # LangGraph state graph & convergence evaluator
│   ├── gateway/               # LLM gateway, rate limiter, and circuit breaker (Phase 3)
│   ├── assessment/            # End-to-end orchestration, audit store & CLI (Phase 6)
│   │   ├── orchestrator.py    # run_assessment: Tier 1/2 → Tier 3 → report & audit record
│   │   ├── audit_store.py     # Append-only SQLite audit store (WAL, SHA-256 verification)
│   │   ├── reconstruct.py     # Deterministic report reconstruction from stored record
│   │   ├── models.py          # AssessmentRequest, AuditRecord, VersionManifest, ExecutionMode
│   │   ├── profiles.py        # Checked-in sample presets & request builder
│   │   ├── tier1_client.py    # In-process / HTTP Tier 1 scorers
│   │   ├── sample_profiles.json
│   │   └── cli.py             # UI-independent CLI: assess / list / reconstruct
│   ├── dashboard/             # FastAPI + Jinja2 risk dashboard & JSON API (Phase 6)
│   │   ├── app.py             # create_app factory; ASGI entrypoint src.dashboard.app:app
│   │   ├── api.py             # Read-only JSON API (/api/v1/...)
│   │   ├── views.py           # Server-rendered HTML views
│   │   ├── dependencies.py    # Execution-mode dispatch & dependency injection
│   │   ├── governance.py      # A-04 / Gate 4 / INV-10 disclosure context
│   │   ├── replay.py          # Offline replay library & scripted gateway
│   │   └── templates/ · static/
│   ├── pipelines/             # Deterministic training & feature engineering pipelines
│   │   ├── feature/           # Split & Yeo-Johnson transforms (ADR-024/025/026)
│   │   ├── training/          # 12-config model training, calibration & promotion (ADR-027)
│   │   ├── data_contracts.py  # Great Expectations data contracts (ADR-013)
│   │   ├── validate_gate.py   # DVC validation gate runner (INV-7 / ADR-007)
│   │   └── tracking.py        # MLflow experiment tracking wiring
│   ├── schemas/               # Cross-tier contract schemas (EvidenceBundle, CANONICAL_FEATURES)
│   ├── config/                # Strongly-typed loader for params.yaml
│   └── utils/                 # Logging, exception handling, and custom error types
├── reports/
│   ├── docs/
│   │   ├── implementation_roadmap.md  # Non-authoritative phase sequencing & exit criteria
│   │   ├── architecture/      # blueprint.md (target architecture) + system_design.md (actual state + ADR ledger)
│   │   ├── grounding/      # scoping_doc.md, prd.md, user_story.md
│   │   ├── evaluations/       # model_leaderboard.md, capability_profile_gates.md
│   │   ├── phases/            # Per-phase implementation plans, execution evidence & PIRs
│   │   │   └── phase_0/ · … · phase_7/
│   │   ├── runbooks/          # operations.md, challenges_and_solutions_guide.md
│   │   └── specs/             # Feature lifecycle
│   └── model_leaderboard.csv  # Machine-readable 12-configuration benchmark metrics
├── tests/
│   ├── unit/                  # Unit tests (config, features, transforms, pipeline, gates, serving, simulation)
│   ├── benchmarks/            # Latency regression gate (P95 < 5.0ms @ N=10,000)
│   └── integration/           # Integration tests (adversarial gate, container live scoring)
├── artifacts/                 # Promoted frozen model bundle & feature transformer (gitignored)
├── params.yaml                # Global parameters, split ratios, seeds, thresholds & rating table
├── pyproject.toml             # uv package management, tool configs, dependency groups
├── Dockerfile                 # Hardened multi-stage serving image (non-root, zero MLflow runtime)
├── docker-compose.yaml        # Local full-stack orchestration
└── dvc.yaml                   # DVC pipeline definitions
```

---

## 📚 Documentation Index

The complete architectural, product, and governance documentation set is organized into the **Six Pillars of Grounding** under `reports/docs/`:

| Document | Purpose & Description |
| :--- | :--- |
| **[Machine Learning Canvas](reports/docs/grounding/canvas.md)** | Strategic one-page overview of business value, ML objectives, simulation tiers, and evaluation metrics. |
| **[Project Charter](reports/docs/grounding/project_charter.md)** | Project scope, target personas, ROI appraisal, Definition of Done, and cost models. |
| **[User Stories & Problem Framing](reports/docs/grounding/user_story.md)** | Stakeholder personas, 5 Whys root cause analysis, Jobs-to-be-Done, and user journeys. |
| **[Product Requirements Document (PRD)](reports/docs/grounding/prd.md)** | Functional requirements (FR1–FR13), non-functional requirements, release gates, and governance rules. |
| **[Implementation Roadmap](reports/docs/implementation_roadmap.md)** | Non-authoritative phase sequencing (Phase 0 through Phase 7): capabilities, dependency order, and evidence-based exit criteria. |
| **[Architecture & Engineering Blueprint](reports/docs/architecture/blueprint.md)** | Target architecture, contracts, deployment shape, security and quality standards, and blueprint acceptance criteria. |
| **[System Design & ADRs](reports/docs/architecture/system_design.md)** | Implemented-state record and formal decision ledger (**ADR-001 through ADR-036**). |
| **[Model Evaluation Leaderboard](reports/docs/evaluations/model_leaderboard.md)** | Auditable benchmark report of all 12 trained/calibrated model configurations with sample density caveats. |
| **[Operations Runbook](reports/docs/runbooks/operations.md)** | How to set up, start Tier 1 and the dashboard, run offline-replay assessments, verify audit records, and read the governance disclosures and known limitations. |
| **[Challenges & Solutions Guide](reports/docs/runbooks/challenges_and_solutions_guide.md)** | Operational runbook mapping anticipated/encountered failure modes to validated solutions. |

---

## 🚀 Getting Started

### Prerequisites
- Python 3.12+
- [uv](https://github.com/astral-sh/uv) installed
- Git; Docker (optional, for the lean Tier 1 container)

### 1. Clone & Install Dependencies
```bash
git clone https://github.com/SebastianGarrido2790/ACRAS.git
cd ACRAS

# Create the virtual environment from the locked dependency set
uv sync --frozen
```
> Assessments and Tier 1 serving need the frozen model bundle at `artifacts/promoted_model_bundle.joblib`. It is gitignored, so it must be present locally (or exported by the gated training/promotion path) before scoring runs.

### 2. Configure Environment Variables
Offline replay needs **no provider keys**. For `live_gateway` execution, export provider keys in your shell; `.env` files are not loaded automatically (`.env.example` documents the variable names):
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

### 3. Start Tier 1 and the Dashboard
```bash
# Tier 1 serving API (http://localhost:8000/health, /predict)
uv run uvicorn src.tier1_ml.app:app --host 0.0.0.0 --port 8000

# Risk dashboard + JSON API (http://127.0.0.1:8080)
uv run uvicorn src.dashboard.app:app --host 127.0.0.1 --port 8080
```
The dashboard scores via the in-process Tier 1 scorer by default, so Tier 1 need not be started separately for an assessment. To run a sample offline-replay assessment with no keys, open the dashboard, select `sme-manufacturing-stable` or `sme-retail-stressed`, choose `offline_replay`, and submit (or `POST /api/v1/assessments`).

### 4. Use the CLI and Verify Audit Records
```bash
# Run a live-gateway assessment (requires provider keys)
uv run python -m src.assessment.cli --db artifacts/audit/acras_audit.db assess sme-manufacturing-stable --mode live_gateway

# List stored runs and reconstruct a verified report from the audit store
uv run python -m src.assessment.cli --db artifacts/audit/acras_audit.db list
uv run python -m src.assessment.cli --db artifacts/audit/acras_audit.db reconstruct <run_id>
```
> **Known limitation:** standalone CLI `assess --mode offline_replay` is not wired to the replay gateway (it routes through the live gateway and records `incomplete` without keys). Use the dashboard/API offline-replay path above; see the [Operations Runbook](reports/docs/runbooks/operations.md).

---

## 🛠 Development Workflow & Commands

| Task | Command | Description |
| :--- | :--- | :--- |
| **Run Full Test Suite** | `uv run pytest` | Executes unit, integration, and eval test suites. |
| **Lint & Format Check** | `uv run ruff check .` | Enforces linting, import sorting, and formatting rules. |
| **Type Checking** | `uv run pyright` | Validates strict static typing across `src/` and `tests/`. |
| **Reproduce Data Pipeline** | `uv run dvc repro` | Executes DVC pipeline gated by Great Expectations checks. |
| **Train & Benchmark Models** | `uv run python -m src.pipelines.training.train --output-csv reports/model_leaderboard.csv` | Trains 12 configurations, computes calibration metrics, logs to MLflow. |
| **Promote & Export Winner** | `uv run python -m src.pipelines.training.promote` | Gated model promotion (INV-3) & lean bundle serialization. |
| **Launch Tier 1 API** | `uv run uvicorn src.tier1_ml.app:app --host 0.0.0.0 --port 8000` | Starts the lean Tier 1 FastAPI microservice. |
| **Launch Dashboard** | `uv run uvicorn src.dashboard.app:app --host 127.0.0.1 --port 8080` | Starts the FastAPI dashboard and JSON API. |
| **Run Offline Replay** | Dashboard UI or `POST /api/v1/assessments` with `execution_mode: "offline_replay"` | Runs a checked-in preset without provider keys; standalone CLI replay is a known defect. |
| **Verify Audit Record** | `uv run python -m src.assessment.cli --db artifacts/audit/acras_audit.db reconstruct <run_id>` | Reconstructs the report from the stored record and verifies its SHA-256. |
| **Build Tier 1 Serving Image** | `docker build -t acras-tier1:latest .` | Builds lean, hardened serving container without training dependencies. |
| **Run Tier 1 Container** | `docker run --rm -p 8000:8000 acras-tier1:latest` | Starts the lean Tier 1 serving container (bundle baked at build time). |
| **Experiment Tracking** | `uv run mlflow ui` | Launches local MLflow dashboard for model tracking. |

---

## 📄 License & Authors

- **Author:** Sebastián Garrido Arévalo
- **License:** [MIT License](LICENSE.txt)
