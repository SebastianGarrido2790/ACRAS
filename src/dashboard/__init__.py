"""Presentation and transport layer for Phase 6 (P6-02).

The dashboard owns no scoring, simulation, divergence, prompt, threshold, or
approval logic (P6-02-FR-18). It delegates every assessment to `P6-01`
(`src.assessment.orchestrator.run_assessment`) and reads persisted outcomes from
the append-only `AuditStore`.
"""
