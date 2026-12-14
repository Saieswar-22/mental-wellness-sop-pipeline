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


def test_groq_provider_normalizes_sparse_agent_json_and_runs_five_agent_pipeline() -> None:
    """Realistic minimal Groq JSON responses validate across all 5 agents without breaking guardrails."""
    from app.orchestration.orchestrator import PipelineOrchestrator
    from app.schemas.agents import RetrievedPassage
    from app.schemas.common import SourceReference
    from app.schemas.incident import IncidentCreate
    from app.schemas.workflow import IncidentStatus

    def _sparse_groq_handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content.decode("utf-8"))
        sys_msg = body["messages"][0]["content"]
        if "[task=intake]" in sys_msg:
            payload = {
                "summary": "Groq intake summary for distress report coordination.",
                "findings": ["Structured intake captured from narrative."],
            }
        elif "[task=triage]" in sys_msg:
            payload = {
                "summary": "Groq triage summary aligned with Level 2 follow-up.",
                "status": "COMPLETED",
                "concern_assessment": {
                    "urgency_level": "LEVEL 2 — PROMPT HUMAN FOLLOW-UP",
                    "recommended_routing_action": "Route for prompt human advisor outreach.",
                    "recommendation_rationale": "Routine functioning difficulty noted; human outreach needed.",
                    "uncertainty_explanation": "No immediate escalation indicators supplied.",
                },
            }
        elif "[task=sop_retrieval]" in sys_msg:
            payload = {
                "summary": "Groq summarized retrieved MW-003 guidance.",
                "passages": [{"bad": "shape"}],
            }
        elif "[task=response_planning]" in sys_msg:
            payload = {
                "summary": "Groq drafted SOP-grounded steps for Reviewer confirmation.",
                "requires_human_review": False,
                "proposed_steps": [
                    {
                        "step_number": 0,
                        "action": "Assign human coordinator outreach under MW-003 and block hallucinated MW-999.",
                        "responsible_role": "Incident Operator",
                        "is_source_backed": True,
                        "citation_sop_ids": ["MW-003", "MW-999"],
                    }
                ],
            }
        else:
            payload = {
                "summary": "Groq audit summary completed.",
            }
        return httpx.Response(
            200,
            json={"choices": [{"message": {"content": json.dumps(payload)}}]},
        )

    provider = _make_groq_provider(_sparse_groq_handler)
    incident = IncidentCreate(
        title="Groq Hybrid Distress Coordination",
        incident_category="distress_report",
        reporter_role="Incident Operator",
        synthetic_subject_alias="SYNTH-GROQ-01",
        narrative_summary=(
            "Individual reported feeling overwhelmed and having difficulty maintaining daily routine. "
            "No immediate safety concern was reported."
        ),
        is_synthetic=True,
    )
    published_passage = RetrievedPassage(
        reference=SourceReference(
            sop_id="MW-003",
            sop_title="Escalation and Response Coordination",
            version_number="1.0",
            section_number="7",
            section_title="Procedure / Workflow",
            chunk_id="mw-003-v1.0-sec7-c0",
        ),
        content="Coordinate prompt human outreach for distress_report cases requiring follow-up.",
    )
    result = PipelineOrchestrator(provider=provider).run_pipeline(
        incident,
        available_passages=[published_passage],
        published_sop_ids={"MW-003"},
        pause_on_needs_info=True,
    )

    assert result.provider == ProviderMode.GROQ
    assert result.is_simulated is False
    assert result.final_status == IncidentStatus.AWAITING_HUMAN_REVIEW
    assert len(result.executions) == 5
    assert all(e.provider == ProviderMode.GROQ and not e.is_simulated for e in result.executions)
    assert result.triage_output is not None and result.triage_output.concern_assessment is not None
    assert result.triage_output.concern_assessment.urgency_level == "level_2_prompt_human_follow_up"
    assert [r.sop_id for r in result.triage_output.concern_assessment.sop_citations] == ["MW-003"]
    assert result.response_planning_output is not None
    assert result.response_planning_output.requires_human_review is True
    assert result.response_planning_output.proposed_steps[0].citation_sop_ids == ["MW-003"]
    assert result.audit_output is not None
    assert result.audit_output.citations_verified is True


def test_workflow_execution_order_and_groq_context_with_faiss_and_escalation(
    client: TestClient,
    role_headers: dict[RoleName, dict[str, str]],
    migrated_session_factory,
    test_settings: Settings,
) -> None:
    """Verify full 9-step order: Intake -> FAISS Retrieval -> Triage (Groq w/ SOP text) -> Plan -> Audit -> Review."""
    from app.agents.rubric import CONCERN_ASSESSMENT_VERSION
    from app.orchestration.orchestrator import PipelineOrchestrator
    from app.rag.embeddings import DeterministicHashEmbeddingProvider
    from app.rag.retrieval import FAISSSOPRetriever
    from app.rag.storage import LocalFilesystemIndexStorage
    from app.schemas.common import AgentName
    from app.schemas.workflow import IncidentStatus

    admin_h = role_headers[RoleName.ADMINISTRATOR]
    # Publish and ingest a synthetic published SOP into FAISS.
    assert (
        client.post(
            "/api/sops",
            headers=admin_h,
            json={
                "sop_code": "MW-003",
                "title": "Escalation and Response Coordination",
                "owner_department": "Wellness Operations",
            },
        ).status_code
        == 201
    )
    assert (
        client.put(
            "/api/sops/MW-003",
            headers=admin_h,
            json={
                "version_number": "1.0",
                "sections": [
                    {
                        "section_number": 7,
                        "title": "Procedure / Workflow",
                        "content": "Notify duty coordinator immediately when explicit immediate human attention is reported.",
                    }
                ],
            },
        ).status_code
        == 200
    )
    for ep, status_val in (("review", "review"), ("approve", "approved"), ("publish", "published")):
        assert (
            client.post(
                f"/api/sops/MW-003/{ep}",
                headers=admin_h,
                json={"target_status": status_val, "comment": f"Lifecycle {status_val}"},
            ).status_code
            == 200
        )

    assert client.post("/api/rag/rebuild", headers=admin_h).status_code == 200

    with migrated_session_factory() as db:
        storage = LocalFilesystemIndexStorage(test_settings.faiss_index_path)
        retriever = FAISSSOPRetriever(
            db,
            settings=test_settings,
            storage=storage,
            similarity_threshold=0.0,
        )

        # Capture exact HTTP bodies sent to Groq across all stages.
        captured_requests: dict[str, str] = {}

        def _groq_inspector(request: httpx.Request) -> httpx.Response:
            body = json.loads(request.content.decode("utf-8"))
            sys_msg = body["messages"][0]["content"]
            user_msg = body["messages"][1]["content"]
            if "[task=intake]" in sys_msg:
                captured_requests["intake"] = user_msg
                payload = {"summary": "Groq intake captured immediate trigger."}
            elif "[task=sop_retrieval]" in sys_msg:
                captured_requests["sop_retrieval"] = user_msg
                payload = {"summary": "Groq retrieval summarized MW-003."}
            elif "[task=triage]" in sys_msg:
                captured_requests["triage"] = user_msg
                # Attempt downgrade + fake SOP citation; Python must block both.
                payload = {
                    "summary": "Groq triage attempted downgrade.",
                    "concern_assessment": {
                        "urgency_level": "level_3_routine_support_coordination",
                        "escalation_required": False,
                        "recommended_routing_action": "No immediate escalation needed.",
                        "recommendation_rationale": "Downgraded draft test.",
                        "uncertainty_explanation": "Synthetic downgrade test.",
                        "sop_citations": [
                            {
                                "sop_id": "MW-999",
                                "sop_title": "Invented SOP",
                                "version_number": "1.0",
                                "section_number": "1",
                                "section_title": "Fake",
                            }
                        ],
                        "assessment_version": CONCERN_ASSESSMENT_VERSION,
                    },
                }
            elif "[task=response_planning]" in sys_msg:
                captured_requests["response_planning"] = user_msg
                payload = {
                    "summary": "Groq planned coordination using MW-003.",
                    "requires_human_review": False,
                    "proposed_steps": [
                        {
                            "step_number": 1,
                            "action": "Notify duty coordinator immediately under MW-003.",
                            "responsible_role": "Incident Operator",
                            "is_source_backed": True,
                            "citation_sop_ids": ["MW-003", "MW-999"],
                        }
                    ],
                }
            else:
                captured_requests["audit"] = user_msg
                payload = {"summary": "Groq audit verified pipeline."}
            return httpx.Response(
                200,
                json={"choices": [{"message": {"content": json.dumps(payload)}}]},
            )

        groq_provider = _make_groq_provider(_groq_inspector)
        from app.schemas.incident import IncidentCreate

        escalation_incident = IncidentCreate(
            title="Urgent Policy Escalation Verification",
            incident_category="crisis_escalation",
            reporter_role="Duty Coordinator",
            synthetic_subject_alias="SYNTH-FLOW-01",
            narrative_summary=(
                "Immediate human attention required: individual experienced severe acute distress "
                "and coordinator escalation policy was invoked."
            ),
            immediate_safety_concern_reported=True,
            is_synthetic=True,
        )
        groq_res = PipelineOrchestrator(
            provider=groq_provider,
            sop_retriever=retriever,
            db=db,
        ).run_pipeline(
            escalation_incident,
            published_sop_ids={"MW-003"},
            pause_on_needs_info=True,
        )

        # Verify exact workflow execution sequence: Intake -> SOP Retrieval -> Triage -> Planning -> Audit.
        assert [e.agent_name for e in groq_res.executions] == [
            AgentName.INTAKE,
            AgentName.SOP_RETRIEVAL,
            AgentName.TRIAGE,
            AgentName.RESPONSE_PLANNING,
            AgentName.AUDIT,
        ]
        assert groq_res.final_status == IncidentStatus.AWAITING_HUMAN_REVIEW

        # Verify Groq genuinely received narrative, indicators, and FAISS SOP passage text in Triage & Planning.
        for stage in ("triage", "response_planning"):
            assert "severe acute distress" in captured_requests[stage]
            assert "Notify duty coordinator immediately" in captured_requests[stage]
            assert "MW-003" in captured_requests[stage]

        # Verify deterministic guardrails blocked downgrade, stripped MW-999, and kept MW-003.
        assert groq_res.triage_output is not None
        ca = groq_res.triage_output.concern_assessment
        assert ca is not None
        assert ca.urgency_level == "level_1_immediate_human_attention"
        assert ca.escalation_required is True
        assert [r.sop_id for r in ca.sop_citations] == ["MW-003"]
        assert "MW-999" in " ".join(groq_res.triage_output.warnings)
        assert groq_res.response_planning_output is not None
        assert groq_res.response_planning_output.requires_human_review is True
        assert groq_res.response_planning_output.proposed_steps[0].citation_sop_ids == ["MW-003"]

        # Verify Mock mode preserves identical execution sequence & deterministic safety.
        mock_res = PipelineOrchestrator(
            provider=DeterministicMockProvider(),
            sop_retriever=retriever,
            db=db,
        ).run_pipeline(
            escalation_incident,
            published_sop_ids={"MW-003"},
            pause_on_needs_info=True,
        )
        assert [e.agent_name for e in mock_res.executions] == [
            AgentName.INTAKE,
            AgentName.SOP_RETRIEVAL,
            AgentName.TRIAGE,
            AgentName.RESPONSE_PLANNING,
            AgentName.AUDIT,
        ]
        assert mock_res.is_simulated is True
        assert mock_res.final_status == IncidentStatus.AWAITING_HUMAN_REVIEW
        assert (
            mock_res.triage_output is not None
            and mock_res.triage_output.concern_assessment is not None
            and mock_res.triage_output.concern_assessment.urgency_level
            == "level_1_immediate_human_attention"
        )


def test_runtime_provider_switcher_rbac_validation_persistence_and_secret_protection(
    migrated_session_factory,
    test_db_url: str,
    tmp_path,
) -> None:
    """Verify runtime Mock <-> Groq switching, key validation, RBAC, DB persistence, and no secret leaks."""
    from fastapi.testclient import TestClient
    from app.api.dependencies.auth import get_db
    from app.api.routes.settings import get_groq_validation_client
    from app.core.config import get_settings
    from app.core.permissions import RoleName
    from app.core.security import JWTAuthService
    from app.db.models.setting import SystemSetting
    from app.db.models.user import User
    from app.main import create_app
    from app.schemas.user import UserCreate
    from app.services.user_service import create_user

    with migrated_session_factory() as db:
        users = {
            role: create_user(
                db,
                UserCreate(
                    email=f"{role.value}@example.org",
                    full_name=role.value,
                    password="SyntheticPassword123!",
                    role=role,
                ),
            )
            for role in RoleName
        }

    jwt_service = JWTAuthService(
        Settings(app_env="test", jwt_secret_key="test-only-secret-key-at-least-32-chars")
    )
    headers_by_role = {
        role: {
            "Authorization": f"Bearer {jwt_service.issue_token(user.id, user.email, RoleName(user.role))}"
        }
        for role, user in users.items()
    }

    def _build_client(cfg: Settings, groq_status: int = 200, *, connect_err: bool = False) -> TestClient:
        app = create_app(cfg)

        def _db_override():
            s = migrated_session_factory()
            try:
                yield s
            finally:
                s.close()

        def _handler(_request: httpx.Request) -> httpx.Response:
            if connect_err:
                raise httpx.ConnectError("offline")
            return httpx.Response(groq_status, json={"data": []})

        app.dependency_overrides[get_db] = _db_override
        app.dependency_overrides[get_settings] = lambda: cfg
        app.dependency_overrides[get_groq_validation_client] = lambda: httpx.Client(
            transport=httpx.MockTransport(_handler)
        )
        return TestClient(app)

    # 1. Missing GROQ_API_KEY blocks switch and retains Mock.
    no_key_cfg = Settings(
        app_env="test",
        database_url=test_db_url,
        jwt_secret_key="test-only-secret-key-at-least-32-chars",
        llm_provider="mock",
        groq_api_key=None,
        local_storage_path=str(tmp_path / "st1"),
        faiss_index_path=str(tmp_path / "fi1"),
    )
    with _build_client(no_key_cfg) as c_nokey:
        assert c_nokey.get("/api/settings/provider-status", headers=headers_by_role[RoleName.AUDITOR]).json()["provider"] == "mock"
        res_nokey = c_nokey.put(
            "/api/settings/provider",
            headers=headers_by_role[RoleName.ADMINISTRATOR],
            json={"provider": "groq"},
        )
        assert res_nokey.status_code == 400
        assert "GROQ_API_KEY" in res_nokey.json()["detail"]
        assert c_nokey.get("/api/settings/provider-status", headers=headers_by_role[RoleName.ADMINISTRATOR]).json()["provider"] == "mock"

    # 2. Invalid GROQ_API_KEY (401) & unreachable network (503) block switch without exposing secret.
    secret_val = "gsk_test_never_leak_secret_value_12345"
    with_key_cfg = no_key_cfg.model_copy(update={"groq_api_key": secret_val})
    with _build_client(with_key_cfg, groq_status=401) as c_badkey:
        res_401 = c_badkey.put(
            "/api/settings/provider",
            headers=headers_by_role[RoleName.ADMINISTRATOR],
            json={"provider": "groq"},
        )
        assert res_401.status_code == 400
        assert secret_val not in res_401.text
        assert c_badkey.get("/health").json()["llm_provider"] == "mock"

    with _build_client(with_key_cfg, connect_err=True) as c_offline:
        res_503 = c_offline.put(
            "/api/settings/provider",
            headers=headers_by_role[RoleName.ADMINISTRATOR],
            json={"provider": "groq"},
        )
        assert res_503.status_code == 503
        assert c_offline.get("/health").json()["llm_provider"] == "mock"

    # 3. Non-admin RBAC forbidden; secret setting writes blocked; valid Groq switch succeeds at runtime.
    with _build_client(with_key_cfg, groq_status=200) as c_live:
        for role in (RoleName.INCIDENT_OPERATOR, RoleName.REVIEWER, RoleName.AUDITOR):
            assert (
                c_live.put(
                    "/api/settings/provider",
                    headers=headers_by_role[role],
                    json={"provider": "groq"},
                ).status_code
                == 403
            )
            assert (
                c_live.get("/api/settings/provider-status", headers=headers_by_role[role]).status_code
                == 200
            )

        assert (
            c_live.put(
                "/api/settings/groq_api_key",
                headers=headers_by_role[RoleName.ADMINISTRATOR],
                json={"value": "forbidden"},
            ).status_code
            == 400
        )
        assert (
            c_live.put(
                "/api/settings/llm_provider",
                headers=headers_by_role[RoleName.ADMINISTRATOR],
                json={"value": "groq"},
            ).status_code
            == 400
        )

        switched = c_live.put(
            "/api/settings/provider",
            headers=headers_by_role[RoleName.ADMINISTRATOR],
            json={"provider": "groq"},
        )
        assert switched.status_code == 200
        sw_body = switched.json()
        assert sw_body == {
            "provider": "groq",
            "model": "openai/gpt-oss-20b",
            "is_simulated": False,
            "groq_configured": True,
        }
        assert secret_val not in switched.text
        assert c_live.get("/health").json()["llm_provider"] == "groq"
        assert (
            c_live.get("/api/settings/provider-status", headers=headers_by_role[RoleName.REVIEWER]).json()["provider"]
            == "groq"
        )

    # 4. Restart persistence: new app instance retains 'groq' from DB, with zero secrets stored in DB.
    restarted_cfg = no_key_cfg.model_copy(update={"groq_api_key": secret_val, "llm_provider": "mock"})
    with _build_client(restarted_cfg, groq_status=200) as c_restarted:
        reloaded = c_restarted.get(
            "/api/settings/provider-status",
            headers=headers_by_role[RoleName.INCIDENT_OPERATOR],
        ).json()
        assert reloaded["provider"] == "groq"
        assert reloaded["is_simulated"] is False

        # Switch Groq -> Mock works offline cleanly.
        back_mock = c_restarted.put(
            "/api/settings/provider",
            headers=headers_by_role[RoleName.ADMINISTRATOR],
            json={"provider": "mock"},
        )
        assert back_mock.status_code == 200
        assert back_mock.json()["provider"] == "mock"
        assert back_mock.json()["is_simulated"] is True

    with migrated_session_factory() as db:
        rows = db.query(SystemSetting).all()
        assert all(secret_val not in r.value for r in rows)
        assert db.query(User).count() == 4


def test_provider_switch_does_not_mutate_in_flight_workflow_mid_run(
    migrated_session_factory,
    test_db_url: str,
    tmp_path,
) -> None:
    """In-flight workflow finishes on its starting provider even if DB provider switches mid-run."""
    from app.core.permissions import RoleName
    from app.orchestration.orchestrator import PipelineOrchestrator
    from app.schemas.incident import IncidentCreate
    from app.schemas.user import UserCreate
    from app.services.incident_service import create_incident, submit_and_process_incident
    from app.services.setting_service import switch_llm_provider
    from app.services.user_service import create_user

    with migrated_session_factory() as db:
        admin = create_user(
            db,
            UserCreate(
                email="admin-concurrent@example.org",
                full_name="Concurrent Admin",
                password="SyntheticPassword123!",
                role=RoleName.ADMINISTRATOR,
            ),
        )
        operator = create_user(
            db,
            UserCreate(
                email="op-concurrent@example.org",
                full_name="Concurrent Operator",
                password="SyntheticPassword123!",
                role=RoleName.INCIDENT_OPERATOR,
            ),
        )
        cfg = Settings(
            app_env="test",
            database_url=test_db_url,
            jwt_secret_key="test-only-secret-key-at-least-32-chars",
            llm_provider="mock",
            groq_api_key="gsk_fake_concurrent_key",
            local_storage_path=str(tmp_path / "st_conc"),
            faiss_index_path=str(tmp_path / "fi_conc"),
        )
        inc_1 = create_incident(
            db,
            IncidentCreate(
                title="In-Flight Mock Workflow",
                incident_category="referral_request",
                reporter_role="Incident Operator",
                synthetic_subject_alias="SYNTH-CONC-1",
                narrative_summary="Routine referral coordination started while Mock provider is active.",
                immediate_safety_concern_reported=False,
                is_synthetic=True,
            ),
            actor=operator,
        )

        # Custom retriever switches DB provider to Groq mid-run (during Stage 2).
        validation_client = httpx.Client(
            transport=httpx.MockTransport(lambda _r: httpx.Response(200, json={"data": []}))
        )

        class _MidRunSwitchRetriever:
            def retrieve(self, query, *, incident_category, supplied_passages=None, limit=5):
                switch_llm_provider(
                    db,
                    target_provider=ProviderMode.GROQ,
                    settings=cfg,
                    actor_id=admin.id,
                    actor_role=RoleName.ADMINISTRATOR,
                    http_client=validation_client,
                )
                return [], "mid-run-switch-test"

        _, res_1, prop_1 = submit_and_process_incident(
            db,
            inc_1.reference_code,
            actor=operator,
            settings=cfg,
            sop_retriever=_MidRunSwitchRetriever(),
        )
        assert res_1.provider == ProviderMode.MOCK
        assert res_1.is_simulated is True
        assert all(ex.provider == ProviderMode.MOCK and ex.is_simulated for ex in res_1.executions)
        assert prop_1 is not None and prop_1.provider == ProviderMode.MOCK

        # Subsequent workflow run started after the switch picks up GroqProvider.
        next_provider = get_llm_provider(cfg, db=db)
        assert isinstance(next_provider, GroqProvider)
        assert next_provider.provider_mode == ProviderMode.GROQ
        assert next_provider.is_simulated is False
