# Tasks — 002 Assessment API, Risk Manager Dashboard & Escalation Surfacing

**Status:** ✅ APPROVED — owner approved 2026-12-11 with the specification and technical plan; execution remains gated by the Phase 6 `execution_plan.md` and stage authorization.
**Phase:** Phase 6 — Dashboard & Audit Layer (`P6-02`)
**Authority:** [`spec.md`](spec.md) and [`plan.md`](plan.md).
**Dependency:** `P6-01` (`001-e2e-audit-persistence`) orchestrator, `AuditStore`, and `reconstruct_report` interfaces.

---

## P6B-T01 — App factory, dependency group, governance context, and health

- **Objective:** Create the FastAPI application factory, dashboard dependency group, Jinja2 template configuration, shared governance context, static mount, and `GET /health`.
- **Requirements:** `P6-02-FR-05`, `P6-02-FR-15`, `P6-02-FR-17`.
- **Affected components:** `src/dashboard/app.py`, `src/dashboard/dependencies.py`, `src/dashboard/governance.py`, `src/dashboard/schemas.py`, `pyproject.toml`, `uv.lock`.
- **Done when:** `create_app(...)` builds with injected fakes; `jinja2` is in the `dashboard` group (excluded from `--no-default-groups`); `/health` reports store/scorer readiness and governance metadata without secrets; `Dockerfile` is unchanged.

## P6B-T02 — JSON API routes and error mapping

- **Objective:** Implement presets, assessment submission, run list/detail, trace, and reconstruction endpoints with typed responses and error mapping.
- **Requirements:** `P6-02-FR-01`…`05`, `P6-02-FR-08`, `P6-02-FR-12`.
- **Affected components:** `src/dashboard/api.py`, `src/dashboard/schemas.py`, `src/dashboard/dependencies.py`.
- **Done when:** `201`/`422`/`404`/`503` and integrity mappings match the spec; `incomplete` returns `report=null`; list filters (`all`, `success`, `escalate`, `incomplete`, `needs_review`) order newest-first; no response contains an approval field or secrets.

## P6B-T03 — HTML views, submission flow, and reconstruction action

- **Objective:** Implement home/submission, queue, report detail, trace, and error views with escaped rendering and the on-demand verify/reconstruct action.
- **Requirements:** `P6-02-FR-06`…`12`.
- **Affected components:** `src/dashboard/views.py`, `src/dashboard/templates/`, `src/dashboard/static/`, `src/dashboard/app.py`.
- **Done when:** Preset selection + editable accounting/Tier 3 fields + JSON paste submit through the API; report and queue render all required fields; `incomplete` shows no report; offline badge and governance notices appear on every page; verify action displays verified/failed without unverified prose.

## P6B-T04 — Execution modes, scripted replay, and pacing wrapper

- **Objective:** Wire `live_gateway` and `offline_replay`, checked-in preset verdict fixtures, preset-only replay validation, and optional `call_delay_s` pacing.
- **Requirements:** `P6-02-FR-13`, `P6-02-FR-14`, `P6-02-FR-16`.
- **Affected components:** `src/dashboard/replay.py`, `src/dashboard/data/replay_verdicts.json`, `src/dashboard/dependencies.py`, `src/dashboard/api.py`.
- **Done when:** Live calls use the existing gateway and fail to `incomplete` when keys/providers fail; offline replay rejects profiles that do not exactly match a checked-in preset, replays through the real convergence/report path, and carries the offline badge; `call_delay_s` is bounded and defaults to `0.0`; graph caps are untouched.

## P6B-T05 — Security hardening and input/output boundaries

- **Objective:** Enforce auto-escaping, CSP/security headers, strict request validation, safe logging, and read-only post-run behavior.
- **Requirements:** `P6-02-FR-08`, `P6-02-FR-11`, `P6-02-FR-18`; `D6-06`.
- **Affected components:** `src/dashboard/app.py`, `src/dashboard/views.py`, `src/dashboard/templates/`, `src/dashboard/static/`.
- **Done when:** `<script>`/`<img>` payloads in `company_id`, `covenant_flags`, `rationale`, and `limitations` render escaped; no `|safe` is used on untrusted data; no secrets, raw prompts, or completions appear in responses/logs; zero post-run mutation endpoints exist; dashboard holds no scoring logic.

## P6B-T06 — Hermetic test suite and static/container verification

- **Objective:** Add API, view, security, replay, and packaging tests covering acceptance criteria.
- **Requirements:** `P6-02-FR-01`…`18`; Acceptance Criteria 1–7.
- **Affected components:** `tests/unit/test_dashboard_api.py`, `tests/unit/test_dashboard_views.py`, `tests/unit/test_dashboard_security.py`, `tests/unit/test_dashboard_replay.py`.
- **Done when:** All tests run offline via `TestClient` with `tmp_path` SQLite and injected fakes (`0` network, `0` provider keys, `0` DVC); tamper/integrity, XSS, and live-without-keys cases fail closed; `ruff check .`, `pyright`, module-size check, full `pytest`, and `tests/integration/test_container.py` pass.

## P6B-T07 — `D6-05a` bounded live pacing qualification (conditional evidence)

- **Objective:** Run the authorized 2-case live check (1 concurrent, 1 serialized; `≤ 6` gateway calls per case, `≤ $0.05` aggregate) and record latency, fallback, completion, and cost evidence.
- **Requirements:** `P6-02-FR-16`; implementation plan `D6-05a` Option 3.
- **Affected components:** `../implementation_plan.md` (`D6-05a` evidence); no production code required.
- **Done when:** Evidence is recorded and the pacing default is either retained at `0.0` or changed on that evidence; if keys are unavailable, the conservative `0.0` default is retained and the limitation is recorded. Not part of routine CI.

---

## Traceability

| Requirement Group | Task(s) |
| --- | --- |
| `P6-02-FR-01`…`05`, `P6-02-FR-08`, `P6-02-FR-12` | `P6B-T02`, `P6B-T06` |
| `P6-02-FR-06`…`12` | `P6B-T03`, `P6B-T06` |
| `P6-02-FR-13`, `P6-02-FR-14`, `P6-02-FR-16` | `P6B-T04`, `P6B-T06`, `P6B-T07` |
| `P6-02-FR-05`, `P6-02-FR-15`, `P6-02-FR-17`, `P6-02-FR-18` | `P6B-T01`, `P6B-T05`, `P6B-T06` |
| Acceptance Criteria 1–7 | `P6B-T06` |
