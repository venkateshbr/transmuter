"""Capture synthetic external payloads locally; these tests never call a provider."""

from __future__ import annotations

import json
from contextlib import nullcontext
from copy import deepcopy
from types import SimpleNamespace
from uuid import UUID

import pytest

from app.agents import initiative_intake_agent as intake
from app.agents import status_update_agent as status_agent
from app.core.auth import CurrentUser
from app.core.config import settings
from app.core.pii import mask_pii, tenant_display_names
from app.domain.initiative_context import InitiativeContextPullResult
from app.domain.initiative_intake import InitiativeIntakeRequest
from app.domain.initiatives import InitiativeCreate
from app.services.ai import AIService
from app.services.transmuter_ai_runtime import TransmuterAIRuntime

PII = "Avery Stone; synthetic.person@example.invalid; +65 8123 4567"
NAMES = ["Avery Stone"]


def assert_private(value: object) -> None:
    text = json.dumps(value, default=str)
    for raw in ("Avery Stone", "synthetic.person@example.invalid", "+65 8123 4567"):
        assert raw not in text


class TraceCapture:
    def __init__(self) -> None:
        self.inputs: list[object] = []
        self.outputs: list[object] = []

    def create_trace_id(self, **kwargs: object) -> str:
        return "1" * 32

    def get_trace_url(self, **kwargs: object) -> str:
        return "https://trace.example.invalid/synthetic"

    def start_as_current_observation(self, **kwargs: object) -> object:
        self.inputs.append(kwargs["input"])
        return nullcontext()

    def update_current_span(self, **kwargs: object) -> None:
        self.outputs.append(kwargs["output"])

    def flush(self) -> None:
        pass


class AgentCapture:
    def __init__(self, output: object) -> None:
        self.output = output
        self.prompts: list[str] = []

    async def run(self, prompt: str) -> object:
        self.prompts.append(prompt)
        return SimpleNamespace(output=self.output)


def context() -> InitiativeContextPullResult:
    return InitiativeContextPullResult(
        initiative_id="synthetic-initiative",
        period_start="2028-01-01",
        period_end="2028-01-31",
        milestones_summary={"completed_this_period": [{"name": PII}]},
        kpis_summary={"kpis": [{"name": PII}]},
        risks_summary={"new_this_period": [{"description": PII}]},
        financials_summary={"revenue_plan": "9999999999.9999"},
        last_update={"rag_status": "amber", "summary": PII},
        sources=[PII],
    )


def test_recursive_masking_preserves_business_values_and_original_context() -> None:
    raw = {"nested": [{"text": PII}], "date": "2028-01-01", "money": "9999999999.9999", "count": 15}
    original = deepcopy(raw)
    masked = mask_pii(raw, NAMES)
    assert_private(masked)
    assert masked["date"] == raw["date"]
    assert masked["money"] == raw["money"]
    assert masked["count"] == 15
    assert raw == original
    assert mask_pii("Annual planning with ANN", ["Ann"]) == "Annual planning with [User 1]"


@pytest.mark.asyncio
@pytest.mark.parametrize("path", ["suggestions", "narrative", "extract"])
async def test_intake_provider_and_trace_payloads_are_private(
    monkeypatch: pytest.MonkeyPatch,
    path: str,
) -> None:
    trace = TraceCapture()
    monkeypatch.setattr(intake, "_get_langfuse", lambda: trace)
    monkeypatch.setattr(settings, "ai_enabled", True)
    monkeypatch.setattr(settings, "openrouter_api_key", "synthetic-test-key")
    request = InitiativeIntakeRequest.model_construct(
        initiative=InitiativeCreate(
            name=PII,
            type="cost_reduction",
            impact_type="recurring",
            summary=PII,
            context_problem=PII,
            value_logic=PII,
            dependencies_text=PII,
        )
    )
    original = request.model_dump()
    if path == "suggestions":
        agent = AgentCapture(intake.deterministic_intake_suggestions(request))
        monkeypatch.setattr(intake, "_get_agent", lambda: agent)
        result = await intake.generate_intake_suggestions(request, NAMES)
    elif path == "narrative":
        agent = AgentCapture(intake.deterministic_initiative_narrative(request).draft)
        monkeypatch.setattr(intake, "_get_narrative_agent", lambda: agent)
        result = await intake.generate_initiative_narrative(request, NAMES)
    else:
        agent = AgentCapture(intake.deterministic_field_extraction(PII))
        monkeypatch.setattr(intake, "_get_field_agent", lambda: agent)
        result = await intake.extract_initiative_fields(PII, NAMES)
    assert result.agent_status == "generated"
    assert len(agent.prompts) == 1
    assert_private(agent.prompts)
    assert trace.inputs and trace.outputs
    assert_private(trace.inputs)
    assert_private(trace.outputs)
    assert request.model_dump() == original


@pytest.mark.asyncio
async def test_status_nested_prompt_and_both_trace_paths_are_private(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    trace = TraceCapture()
    monkeypatch.setattr(status_agent, "_get_langfuse", lambda: trace)
    monkeypatch.setattr(settings, "ai_enabled", True)
    monkeypatch.setattr(settings, "openrouter_api_key", "synthetic-test-key")
    raw = context()
    original = raw.model_dump()
    agent = AgentCapture(status_agent.deterministic_status_update(raw, known_names=NAMES))
    monkeypatch.setattr(status_agent, "_get_status_update_agent", lambda: agent)
    result = await status_agent.draft_status_update(raw, NAMES)
    assert result.agent_status == "generated"
    assert len(agent.prompts) == 1
    assert_private(agent.prompts)
    assert "9999999999.9999" in agent.prompts[0]
    assert_private(trace.inputs)
    assert_private(trace.outputs)
    assert raw.model_dump() == original


@pytest.mark.asyncio
async def test_privacy_context_failure_keeps_local_fallback_without_external_payloads(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def forbidden() -> object:
        pytest.fail("No provider may run without a complete tenant name inventory")

    trace = TraceCapture()
    monkeypatch.setattr(intake, "_get_langfuse", lambda: trace)
    monkeypatch.setattr(status_agent, "_get_langfuse", lambda: trace)
    monkeypatch.setattr(intake, "_get_agent", forbidden)
    monkeypatch.setattr(status_agent, "_get_status_update_agent", forbidden)
    monkeypatch.setattr(settings, "ai_enabled", True)
    monkeypatch.setattr(settings, "openrouter_api_key", "synthetic-test-key")
    request = InitiativeIntakeRequest.model_construct(initiative=InitiativeCreate(name=PII))
    result = await intake.generate_intake_suggestions(request, None)
    await status_agent.draft_status_update(context(), None)
    assert result.agent_status != "generated"
    assert trace.inputs == trace.outputs == []


@pytest.mark.asyncio
async def test_actual_ai_masker_sanitizes_captured_hermes_request(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "hermes_context_signing_secret", "x" * 32)
    user = CurrentUser(id=UUID(int=2), tenant_id=UUID(int=1), role="transformation_office")
    basic = AIService(object(), user)
    basic.registry.user_display_names = lambda: NAMES

    class HermesCapture:
        payload: dict = {}

        async def create_response(self, **kwargs: object) -> dict:
            self.payload = kwargs
            return {
                "output": [
                    {"type": "message", "content": [{"type": "output_text", "text": "safe"}]}
                ]
            }

    hermes = HermesCapture()
    result = await TransmuterAIRuntime(basic, hermes)._chat_with_hermes(PII, None)
    assert result["response"] == "safe"
    assert_private(hermes.payload["input_text"])


def test_name_inventory_is_tenant_scoped_and_failure_is_explicit() -> None:
    class NamesQuery:
        calls: list[tuple[str, object]] = []

        def table(self, table: str) -> NamesQuery:
            assert table == "users"
            return self

        def select(self, columns: str) -> NamesQuery:
            assert columns == "display_name"
            return self

        def eq(self, column: str, value: str) -> NamesQuery:
            self.calls.append((column, value))
            return self

        def order(self, column: str) -> NamesQuery:
            assert column == "id"
            return self

        def range(self, start: int, end: int) -> NamesQuery:
            assert (start, end) == (0, 999)
            return self

        def execute(self) -> object:
            return SimpleNamespace(data=[{"display_name": "Avery Stone"}])

    query = NamesQuery()
    assert tenant_display_names(query, "synthetic-tenant") == NAMES
    assert query.calls == [("tenant_id", "synthetic-tenant")]
    assert tenant_display_names(object(), "synthetic-tenant") is None


def test_uuid_tool_references_survive_contact_masking() -> None:
    reference = str(UUID(int=1))
    payload = {"initiative_id": reference, "note": f"{PII}; reference {reference}"}
    masked = mask_pii(payload, NAMES)
    assert masked["initiative_id"] == reference
    assert reference in masked["note"]
    assert_private(masked)
    assert payload["note"].startswith(PII)
