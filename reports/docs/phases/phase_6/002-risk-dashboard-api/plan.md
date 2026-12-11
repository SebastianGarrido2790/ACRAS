# Technical Plan — 002 Assessment API, Risk Manager Dashboard & Escalation Surfacing

**Status:** ✅ APPROVED — owner approved 2026-12-11 with the specification; implementation remains gated by the Phase 6 `execution_plan.md` and stage authorization.
**Phase:** Phase 6 — Dashboard & Audit Layer (`P6-02`)
**Inputs:** [`spec.md`](spec.md); [`../001-e2e-audit-persistence/spec.md`](../001-e2e-audit-persistence/spec.md); [`../implementation_plan.md`](../implementation_plan.md) (`D6-03a`, `D6-04`, `D6-05`, `D6-05a`, `D6-06`); `invariants.md`; `params.yaml`.

---

## 1. Objective and Scope

Deliver the presentation and transport layer over `P6-01`: one FastAPI ASGI application serving a JSON API and server-rendered Jinja2 dashboard, explicit execution-mode handling, read-only escalation surfacing, trace inspection, deterministic reconstruction verification, and mandatory governance disclosures.

No scoring, simulation, divergence, prompt, threshold, or approval logic lives here. `src/tier1_ml/` and `Dockerfile` remain untouched.

---

## 2. Design

### 2.1 Module Layout

| Artifact | Purpose |
| --- | --- |
| `src/dashboard/app.py` | `create_app(...)` factory: mounts routers/static, configures Jinja2 templates and exception handlers; ASGI target `src.dashboard.app:app`. |
| `src/dashboard/api.py` | JSON routes: presets, assessments, runs list/detail, trace, reconstruct, health. |
| `src/dashboard/views.py` | HTML routes: `/`, `/queue`, `/runs/{run_id}`, `/runs/{run_id}/trace`, not-found page. |
| `src/dashboard/dependencies.py` | App-state wiring for `AuditStore`, `P6-01` orchestrator, Tier 1 scorer, gateway factory, and runtime settings; injectable for tests. |
| `src/dashboard/schemas.py` | Response models: assessment result, run summary, governance disclosures, reconstruction verification, health. |
| `src/dashboard/governance.py` | Single source for A-04 CV Brier `0.022884`, optimistic `0.020766`, `provisional-phase5` / `Gate 4 not passed`, and INV-10 notice text. |
| `src/dashboard/replay.py` | `ScriptedReplayCompleter` and preset/verdict lookup for `offline_replay`; persona identified from the system prompt. |
| `src/dashboard/data/replay_verdicts.json` | Checked-in scripted CRO/Growth/Capital verdicts keyed by preset ID. |
| `src/dashboard/templates/` | `base.html`, `index.html`, `queue.html`, `run_detail.html`, `trace.html`, `error.html`. |
| `src/dashboard/static/` | `styles.css`, `app.js` (external; no inline script). |

### 2.2 Application Wiring

- `create_app(*, audit_store=None, orchestrator=None, scorer=None, gateway_factory=None, replay_factory=None, settings=None)` builds concrete defaults when not injected, so `TestClient` can run fully offline with `tmp_path` SQLite and scripted completers.
- Routers share app state; no module-level mutable singletons beyond the ASGI `app = create_app()` entrypoint.
- Jinja2 auto-escaping stays enabled; templates receive a global governance context.
- Static files are mounted under `/static`; the app serves no user-uploaded files.

### 2.3 Execution Modes

- **`live_gateway`:** lazily construct/reuse the existing `GatewayService` from `params.yaml`; pass it to `P6-01`. Missing keys or provider failures surface as Tier 3 `incomplete` records (no silent replay fallback, no approval).
- **`offline_replay`:** require the submitted dual-block profile to match a checked-in preset exactly; reject divergent client edits (`422`). A `ScriptedReplayCompleter` identifies the persona from the system prompt and returns that preset's verdict JSON through the real Tier 3 graph/convergence/report/persistence path.
- Replay `GatewayResult`s use provider `offline_replay`, model `scripted-preset`, zero token usage, and `cost_usd=0.0`, so replay does not trigger false `cost_unknown` escalation while the badge and trace make the mode explicit.
- **Pacing (`D6-05a`):** optional `PacedGatewayCompleter` wrapper serializes calls with a configurable `call_delay_s` (`0.0`–`5.0`, default `0.0`). `graph.py` caps stay untouched. The default remains `0.0` until the authorized bounded two-case check supplies evidence; the result is recorded in the implementation plan.

### 2.4 Governance Disclosures

`governance.py` exposes typed constants used by every HTML page and API assessment/run response:

- Tier 1 conservative CV Brier `0.022884` vs. optimistic `0.020766` (A-04).
- Tier 3 `calibration: provisional-phase5`, `Gate 4: not passed`.
- INV-10 decision-support notice and no-auto-approval statement.
- Run-level execution-mode badge, including `OFFLINE REPLAY — NOT LIVE LLM INFERENCE`.

### 2.5 API and Error Mapping

| Condition | Mapping |
| --- | --- |
| Invalid `AssessmentRequest` | `422` structured validation detail; no record |
| Pre-Tier 3 typed failure (Tier 1/2) | `503` typed error; no record |
| Tier 3 `incomplete` | `201` with `status="incomplete"`, `report=null`, `human_review_required=true` |
| Unknown `run_id` | `404` |
| Integrity/hash failure | `422` integrity error; no unverified prose |
| Audit store unavailable | `503` |
| Replay without preset verdicts | `422` |

Response models never carry an `approved` field; status labels are explicitly convergence states.

### 2.6 Packaging Boundary

- Add `[dependency-groups] dashboard = ["jinja2>=3.1,<4"]`; add `dashboard` to `[tool.uv] default-groups` so `uv run` works locally.
- No `python-multipart`: dashboard submission uses a JSON `fetch` call to `POST /api/v1/assessments`, then redirects to the run view; full JSON paste/upload uses the same path.
- `Dockerfile` keeps `--no-default-groups`, so `jinja2` and the dashboard never enter the lean Tier 1 image.
- Update `uv.lock`; no other runtime dependency is added.

---

## 3. Data and Control Flow

1. Browser loads `/`; the server renders preset metadata, editable accounting/Tier 3 fields, mode selector, and governance notice.
2. Browser submits JSON to `POST /api/v1/assessments`.
3. API validates the request, selects the P6-01 orchestrator with either the live gateway or preset-scripted completer, and persists the `AuditRecord`.
4. API returns `run_id`, status, report/null, mode, and disclosures; the browser redirects to `/runs/{run_id}`.
5. Report/queue/trace views read persisted records and render escaped, attributed content; trace view calls `GET /api/v1/runs/{run_id}/reconstruct` on demand.
6. Reconstruction runs only through P6-01's deterministic builder and verifies the stored hash; the UI shows verified/failed, never unverified prose.

---

## 4. Testing Strategy

- **`tests/unit/test_dashboard_api.py`:** preset list, assessment success/escalate/incomplete, run list filters/ordering, detail/trace/reconstruct, `404`, `422`, `503`, integrity failure, no `approved` field.
- **`tests/unit/test_dashboard_views.py`:** home/queue/detail/trace render, incomplete shows no report, offline badge, governance notices, unknown-run page.
- **`tests/unit/test_dashboard_security.py`:** `<script>`/`<img>` payloads in `company_id`, `covenant_flags`, `rationale`, `limitations` are escaped; CSP/security headers; no secrets or raw prompts in responses.
- **`tests/unit/test_dashboard_replay.py`:** preset-only replay, divergent edits rejected, scripted verdicts flow through real convergence, live-without-keys yields `incomplete`, pacing wrapper respects caps.
- **Package/container:** `tests/integration/test_container.py` remains unchanged and passing; `Dockerfile` diff is empty.
- All dashboard tests use `TestClient`, `tmp_path` SQLite, and injected fakes; no network, provider keys, DVC data, or Streamlit.

---

## 5. Security and Observability

- Jinja2 auto-escaping; no `|safe` on request- or model-derived strings; external-only JS under a restrictive CSP.
- Strict Pydantic validation (`extra="forbid"`); response models exclude secrets and raw prompts.
- Same-origin JSON submission; no post-run mutation routes; read-only queue.
- Structured server logs contain run IDs, status, and error category only — never request bodies containing profile data or credentials.
- Health reports store/scorer readiness and governance metadata only.

---

## 6. Traceability

| Requirement | Plan Section | Primary Evidence |
| --- | --- | --- |
| `P6-02-FR-01`…`05` | §2.2, §2.5 | API route tests (`201`/`422`/`404`/`503`) |
| `P6-02-FR-06`…`08` | §2.1, §3 | Submission/view validation tests |
| `P6-02-FR-09`…`12` | §2.1, §2.4, §3 | Report/queue/trace render + reconstruction tests |
| `P6-02-FR-13`…`16` | §2.3, §2.4 | Mode-isolation, replay, pacing, disclosure tests |
| `P6-02-FR-17`…`18` | §2.6 | Dependency-group and container-boundary checks |

---

## 7. Risks and Open Items

- **`D6-05a` unresolved:** default `call_delay_s=0.0`; the bounded two-case check may change the default only after evidence is recorded.
- **P6-01 timing:** dashboard work depends on P6-01's published orchestrator/store/reconstruction interfaces. If 001 is not implemented first, only app scaffolding and fixtures can proceed.
- **Free-tier provider behavior:** live interactive reliability remains unverified until the D6-05a check; offline replay is the deterministic demo path.
