"""Unit and contract tests for LLMProvider, DeterministicMockProvider, and GroqProvider."""

from __future__ import annotations

import json

import httpx
import pytest
from fastapi.testclient import TestClient
from pydantic import BaseModel

from app.core.config import Settings
from app.core.permissions import RoleName
from app.providers.base import (
    LLMRequest,
    ProviderConfigurationError,
    ProviderRateLimitError,
    ProviderResponseValidationError,
    ProviderTimeoutError,
    ProviderUnavailableError,
)
from app.providers.factory import get_llm_provider
from app.providers.groq_provider import GroqProvider
from app.providers.mock_provider import DeterministicMockProvider
from app.schemas.agents import (
    AuditAgentOutput,
    IntakeAgentOutput,
    ResponsePlanningAgentOutput,
    SOPRetrievalAgentOutput,
    TriageAgentOutput,
)
from app.schemas.common import AgentExecutionStatus, ProviderMode


class _CustomStructuredSchema(BaseModel):
    topic: str
    count: int
    simulated: bool


def test_factory_defaults_to_mock_without_credentials() -> None:
    provider = get_llm_provider(Settings(llm_provider="mock", groq_api_key=None))
    assert isinstance(provider, DeterministicMockProvider)
    assert provider.provider_mode == ProviderMode.MOCK
    assert provider.is_simulated is True


def test_factory_requires_groq_key_in_groq_mode() -> None:
    with pytest.raises(ProviderConfigurationError):
        get_llm_provider(Settings(llm_provider="groq", groq_api_key=None))
    with pytest.raises(ProviderConfigurationError):
        get_llm_provider(Settings(llm_provider="groq", groq_api_key="   "))


def test_mock_provider_is_deterministic_and_labeled_simulated() -> None:
    provider = DeterministicMockProvider()
    req = LLMRequest(
        prompt="Normalize synthetic incident intake.",
        task_type="intake",
        context={"reporter_role": "Advisor", "synthetic_subject_alias": "SYNTH-100"},
    )
    model_a, resp_a = provider.generate_model(req, IntakeAgentOutput)
    model_b, resp_b = provider.generate_model(req, IntakeAgentOutput)

    assert resp_a.data == resp_b.data
    assert resp_a.raw_text == resp_b.raw_text
    assert resp_a.prompt_hash == resp_b.prompt_hash
    assert resp_a.provider == ProviderMode.MOCK
    assert resp_a.model == "deterministic-v1"
    assert resp_a.is_simulated is True
    assert model_a.is_simulated is True
    assert "[SIMULATED MOCK OUTPUT]" in model_a.summary
    assert model_a.normalized_fields["synthetic_subject_alias"] == "SYNTH-100"
    assert model_a == model_b


@pytest.mark.parametrize(
    ("task_type", "schema_cls", "scenario"),
    [
        ("intake", IntakeAgentOutput, "missing_info"),
        ("intake", IntakeAgentOutput, "contradictory"),
        ("triage", TriageAgentOutput, "immediate_concern"),
        ("sop_retrieval", SOPRetrievalAgentOutput, "no_sop_match"),
        ("response_planning", ResponsePlanningAgentOutput, "complete"),
        ("audit", AuditAgentOutput, "complete"),
    ],
)
def test_mock_provider_validates_all_agent_schemas(
    task_type: str,
    schema_cls: type[BaseModel],
    scenario: str,
) -> None:
    provider = DeterministicMockProvider()
    model, resp = provider.generate_model(
        LLMRequest(
            prompt="Run synthetic scenario stage.",
            task_type=task_type,
            context={"scenario": scenario},
        ),
        schema_cls,
    )
    assert resp.is_simulated is True
    assert resp.provider == ProviderMode.MOCK
    assert isinstance(model, schema_cls)


def test_mock_provider_generic_pydantic_and_dict_schemas() -> None:
    provider = DeterministicMockProvider()
    resp_dict = provider.generate(
        "Summarize request",
        response_schema={"type": "object", "required": ["decision", "notes"]},
    )
    assert resp_dict.data["decision"] == "mock_decision"
    assert resp_dict.data["notes"] == "mock_notes"

    custom_model, resp_model = provider.generate_model(
        LLMRequest(prompt="Custom schema test"),
        _CustomStructuredSchema,
    )
    assert custom_model.topic == "mock_topic"
    assert custom_model.count == 1
    assert resp_model.is_simulated is True


def _make_groq_provider(handler) -> GroqProvider:
    transport = httpx.MockTransport(handler)
    client = httpx.Client(transport=transport)
    settings = Settings(
        llm_provider="groq",
        groq_api_key="gsk_fake_test_key_never_real",
        groq_model="llama-3.3-70b-versatile",
        groq_timeout_seconds=5,
    )
    provider = get_llm_provider(settings, http_client=client)
    assert isinstance(provider, GroqProvider)
    return provider


def test_groq_provider_validates_fenced_json_and_metadata() -> None:
    captured_auth: list[str] = []
    captured_body: list[dict[str, object]] = []

    valid_payload = IntakeAgentOutput(
        status=AgentExecutionStatus.COMPLETED,
        summary="Normalized synthetic intake via Groq.",
        findings=["All required fields present."],
        normalized_fields={"reporter_role": "Advisor"},
        provider=ProviderMode.GROQ,
        model="llama-3.3-70b-versatile",
        is_simulated=False,
    ).model_dump(mode="json")

    def _handler(request: httpx.Request) -> httpx.Response:
        captured_auth.append(request.headers.get("Authorization", ""))
        captured_body.append(json.loads(request.content.decode("utf-8")))
        return httpx.Response(
            200,
            json={
                "choices": [
                    {
                        "message": {
                            "content": f"```json\n{json.dumps(valid_payload)}\n```"
                        }
                    }
                ]
            },
        )

    provider = _make_groq_provider(_handler)
    model, resp = provider.generate_model(
        LLMRequest(prompt="Normalize synthetic intake.", task_type="intake"),
        IntakeAgentOutput,
    )

    assert captured_auth == ["Bearer gsk_fake_test_key_never_real"]
    assert captured_body[0]["model"] == "llama-3.3-70b-versatile"
    assert captured_body[0]["response_format"] == {"type": "json_object"}
    assert resp.provider == ProviderMode.GROQ
    assert resp.model == "llama-3.3-70b-versatile"
    assert resp.is_simulated is False
    assert model.summary == "Normalized synthetic intake via Groq."


def test_groq_provider_handles_timeout_rate_limit_auth_and_unavailable() -> None:
    def _timeout(_request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("timed out")

    with pytest.raises(ProviderTimeoutError):
        _make_groq_provider(_timeout).generate("hello")

    def _rate_limit(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(429, json={"error": {"message": "rate limit"}})

    with pytest.raises(ProviderRateLimitError):
        _make_groq_provider(_rate_limit).generate("hello")

    def _bad_auth(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(401, json={"error": {"message": "invalid key"}})

    with pytest.raises(ProviderConfigurationError) as exc_info:
        _make_groq_provider(_bad_auth).generate("hello")
    assert "gsk_fake_test_key_never_real" not in str(exc_info.value)

    def _upstream_down(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(503, text="service unavailable")

    with pytest.raises(ProviderUnavailableError):
        _make_groq_provider(_upstream_down).generate("hello")

    def _network_error(_request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("offline")

    with pytest.raises(ProviderUnavailableError):
        _make_groq_provider(_network_error).generate("hello")


def test_groq_provider_rejects_invalid_json_or_schema_mismatch() -> None:
    def _non_json(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={"choices": [{"message": {"content": "Not JSON prose"}}]},
        )

    with pytest.raises(ProviderResponseValidationError):
        _make_groq_provider(_non_json).generate("hello", response_schema=IntakeAgentOutput)

    def _wrong_schema(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={"choices": [{"message": {"content": '{"wrong": "shape"}'}}]},
        )

    with pytest.raises(ProviderResponseValidationError):
        _make_groq_provider(_wrong_schema).generate(
            "hello", response_schema=IntakeAgentOutput
        )


def test_provider_status_endpoint_exposes_non_secret_metadata(
    client: TestClient,
    role_headers: dict[RoleName, dict[str, str]],
) -> None:
    assert client.get("/api/settings/provider-status").status_code == 401

    res = client.get(
        "/api/settings/provider-status",
        headers=role_headers[RoleName.INCIDENT_OPERATOR],
    )
    assert res.status_code == 200
    body = res.json()
    assert body == {
        "provider": "mock",
        "model": "deterministic-v1",
        "is_simulated": True,
        "groq_configured": False,
    }
