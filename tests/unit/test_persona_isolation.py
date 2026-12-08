"""Structural isolation tests for the three persona prompts (P4-02).

These tests fail if a persona's outbound request can see another persona's key,
verdict, or rationale, or if the shared digest differs between personas beyond
the role/rubric framing.
"""

from __future__ import annotations

import ast
import inspect
import json
import re
from pathlib import Path
from typing import Any

import pytest

from src.agents.persona_worker import run
from src.agents.prompts import capital, cro, digest, growth
from src.agents.prompts.digest import PersonaKey
from src.config.loader import Tier3Config
from src.gateway.contracts import GatewayRequest, GatewayResult

FIXTURE_DIR = Path(__file__).parent.parent / "fixtures"
AGENTS_SRC = Path(__file__).parents[2] / "src" / "agents"

CONFIG = Tier3Config(
    divergence_threshold=0.35,
    tier1_confidence_threshold=0.4,
    tier1_confidence_proxy="rating_boundary_margin",
    band_dispersion_ref=1.0,
    max_tokens_per_persona=512,
    max_gateway_calls_per_report=6,
    report_timeout_s=60.0,
    cost_cap_usd_per_report=1.0,
    calibration="provisional-phase5",
)

PERSONAS = ("cro", "growth", "capital")
MODULES = {"cro": cro, "growth": growth, "capital": capital}


def load_bundle(filename: str):
    data: dict[str, Any] = json.loads((FIXTURE_DIR / filename).read_text(encoding="utf-8"))
    data.pop("_fixture", None)
    data.pop("_version", None)
    from src.schemas.evidence_bundle import EvidenceBundle

    return EvidenceBundle(**data)


class OneShotGateway:
    def __init__(self, persona: str) -> None:
        self.persona = persona
        self.request: GatewayRequest | None = None

    def complete(self, request: GatewayRequest) -> GatewayResult:
        self.request = request
        return GatewayResult(
            correlation_id=request.correlation_id,
            content=json.dumps(
                {
                    "persona": self.persona,
                    "recommendation": "conditional",
                    "lean": 0.0,
                    "confidence": 0.5,
                    "rationale": "Uniform temperature check rationale.",
                }
            ),
            provider="fake-provider",
            model="fake-model",
            latency_ms=1.0,
        )


def outbound_text(request: GatewayRequest) -> str:
    return "\n".join(message.content for message in request.messages)


@pytest.mark.parametrize("persona", PERSONAS)
def test_outbound_request_contains_no_other_persona_key_or_verdict(
    persona: str,
) -> None:
    bundle = load_bundle("sc_03_bundle.json")
    assert bundle.persona_verdicts is not None

    module = MODULES[persona]
    messages = module.build_messages(bundle)
    request = GatewayRequest(
        correlation_id="corr-isolation",
        messages=messages,
        max_tokens=CONFIG.max_tokens_per_persona,
        temperature=0.0,
        json_mode=True,
    )
    text = outbound_text(request)

    for other in PERSONAS:
        if other == persona:
            continue
        assert re.search(rf"\b{other}\b", text, re.IGNORECASE) is None
        other_verdict = bundle.persona_verdicts[other]
        assert other_verdict.rationale not in text


def test_digest_is_identical_across_personas() -> None:
    bundle = load_bundle("sc_03_bundle.json")
    digests = {
        persona: module.build_messages(bundle)[1].content for persona, module in MODULES.items()
    }
    assert len(set(digests.values())) == 1
    assert digests["cro"] == digest.render_digest(bundle)


def test_system_prompts_differ_only_by_role_and_rubric() -> None:
    bundle = load_bundle("sc_03_bundle.json")
    systems = {
        persona: module.build_messages(bundle)[0].content for persona, module in MODULES.items()
    }
    assert len(set(systems.values())) == 3
    for persona, system in systems.items():
        assert persona in system
        assert "EVIDENCE DIGEST" not in system


def test_bundle_persona_verdicts_never_enter_the_digest() -> None:
    bundle = load_bundle("sc_03_bundle.json")
    assert bundle.persona_verdicts is not None
    text = digest.render_digest(bundle)
    for other_verdict in bundle.persona_verdicts.values():
        assert other_verdict.rationale not in text
    assert "persona_verdicts" not in text


def test_missing_evidence_renders_explicit_not_available() -> None:
    bundle = load_bundle("sc_04_bundle.json")
    text = digest.render_digest(bundle)
    assert "covenant_flags: not available" in text
    assert "revenue_growth_rate: not available" in text
    assert "pipeline_value_estimate: not available" in text
    assert "concentration_flag: not available" in text
    assert "None" not in text


def test_digest_is_deterministic() -> None:
    bundle = load_bundle("sc_01_bundle.json")
    assert digest.render_digest(bundle) == digest.render_digest(bundle)


def test_prompt_version_is_recorded() -> None:
    assert digest.PROMPT_VERSION == "tier3-prompts-v2"


def test_shared_prompt_carries_lean_calibration() -> None:
    bundle = load_bundle("sc_01_bundle.json")
    system = cro.build_messages(bundle)[0].content
    assert "Lean calibration" in system
    assert "at or beyond" in system


def test_each_persona_carries_its_own_decision_rubric() -> None:
    bundle = load_bundle("sc_01_bundle.json")
    systems = {
        persona: module.build_messages(bundle)[0].content for persona, module in MODULES.items()
    }
    for persona, system in systems.items():
        assert "Decision rubric for this mandate:" in system
        assert MODULES[persona].DECISION_RUBRIC.strip() in system
    assert len({module.DECISION_RUBRIC for module in MODULES.values()}) == 3


@pytest.mark.parametrize("persona", PERSONAS)
def test_every_persona_uses_temperature_zero(persona: PersonaKey) -> None:
    gateway = OneShotGateway(persona)
    result = run(persona, load_bundle("sc_01_bundle.json"), gateway, CONFIG, "corr-temp")

    assert result.verdict is not None
    assert gateway.request is not None
    assert gateway.request.temperature == 0.0
    assert gateway.request.json_mode is True


@pytest.mark.parametrize("persona", PERSONAS)
def test_builder_takes_only_the_shared_bundle(persona: str) -> None:
    signature = inspect.signature(MODULES[persona].build_messages)
    assert list(signature.parameters) == ["bundle"]


def test_agents_package_imports_no_provider_sdk() -> None:
    forbidden_roots = {"openai", "groq", "anthropic", "google", "vertexai"}
    violations: list[str] = []
    for path in sorted(AGENTS_SRC.rglob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            names: list[str] = []
            if isinstance(node, ast.Import):
                names = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module:
                names = [node.module]
            for name in names:
                root = name.split(".")[0]
                if root in forbidden_roots:
                    violations.append(f"{path}: {name}")
    assert violations == [], f"provider SDK import under src/agents: {violations}"
