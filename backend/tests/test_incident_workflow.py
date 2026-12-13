"""Comprehensive Phase 6 tests: incident workflow, RAG integration, human review gate, and scenarios."""

from __future__ import annotations

import httpx
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings
from app.core.permissions import RoleName
from app.providers.groq_provider import GroqProvider
from app.rag.embeddings import DeterministicHashEmbeddingProvider
from app.rag.ingestion import ingest_published_sops
from app.rag.retrieval import FAISSSOPRetriever
from app.rag.storage import LocalFilesystemIndexStorage
from app.services.incident_service import submit_and_process_incident
from app.services.user_service import get_user_by_email


def _publish_synthetic_sop(
    client: TestClient,
    admin_headers: dict[str, str],
    *,
    sop_code: str = "MW-001",
    version_number: str = "1.0",
    content: str = (
        "Log synthetic distress_report details, apply non-clinical operational "
        "rubric, and escalate urgent coordination cases to Reviewer."
    ),
) -> dict:
    if version_number == "1.0":
        assert (
            client.post(
                "/api/sops",
                headers=admin_headers,
                json={
                    "sop_code": sop_code,
                    "title": "Incident Intake and Registration",
                    "owner_department": "Operations",
                },
            ).status_code
            == 201
        )
    assert (
        client.put(
            f"/api/sops/{sop_code}",
            headers=admin_headers,
            json={
                "version_number": version_number,
                "sections": [
                    {
                        "section_number": 7,
                        "title": "Procedure / Workflow",
                        "content": content,
                    }
                ],
            },
        ).status_code
        == 200
    )
    assert (
        client.post(
            f"/api/sops/{sop_code}/review",
            headers=admin_headers,
            json={"target_status": "review", "comment": f"Review v{version_number}"},
        ).status_code
        == 200
    )
    assert (
        client.post(
            f"/api/sops/{sop_code}/approve",
            headers=admin_headers,
            json={"target_status": "approved", "comment": f"Approve v{version_number}"},
        ).status_code
        == 200
    )
    pub = client.post(
        f"/api/sops/{sop_code}/publish",
        headers=admin_headers,
        json={"target_status": "published", "comment": f"Publish v{version_number}"},
    )
    assert pub.status_code == 200
    return pub.json()


def _create_complete_incident_payload(alias: str = "SYNTH-601") -> dict:
    return {
        "title": "Synthetic Distress Report Coordination",
        "incident_category": "distress_report",
        "reported_at_text": "2026-12-13 15:00",
        "location_context": "Campus Hall (Synthetic)",
        "reporter_role": "Advisor",
        "synthetic_subject_alias": alias,
        "narrative_summary": (
            "Synthetic distress_report requiring intake registration and "
            "referral coordination through human review."
        ),
        "immediate_safety_concern_reported": True,
        "support_requested": "Coordinator callback",
        "is_synthetic": True,
    }


def test_complete_incident_workflow_rag_approval_finalization_and_timeline(
    client: TestClient,
    role_headers: dict[RoleName, dict[str, str]],
) -> None:
    admin_headers = role_headers[RoleName.ADMINISTRATOR]
    op_headers = role_headers[RoleName.INCIDENT_OPERATOR]
    rev_headers = role_headers[RoleName.REVIEWER]
    aud_headers = role_headers[RoleName.AUDITOR]

    # Publish and index MW-001 v1.0.
    pub_v1 = _publish_synthetic_sop(client, admin_headers, sop_code="MW-001")
    assert client.post("/api/rag/index", headers=admin_headers).status_code == 200

    # 1. Operator creates Draft incident.
    create_res = client.post(
        "/api/incidents",
        headers=op_headers,
        json=_create_complete_incident_payload("SYNTH-601"),
    )
    assert create_res.status_code == 201
    inc = create_res.json()
    inc_id = inc["id"]
    assert inc["status"] == "draft"
    assert inc["reference_code"].startswith("INC-")

    # Cannot finalize directly from Draft (human review gate!).
    assert (
        client.post(f"/api/incidents/{inc_id}/finalize", headers=op_headers).status_code
        == 403
    )

    # 2. Operator submits incident -> runs 5 agents + FAISS RAG -> Awaiting Human Review.
    sub_res = client.post(f"/api/incidents/{inc_id}/submit", headers=op_headers)
    assert sub_res.status_code == 200, sub_res.text
    sub_body = sub_res.json()
    assert sub_body["incident"]["status"] == "awaiting_human_review"
    assert sub_body["workflow_result"]["is_simulated"] is True
    assert len(sub_body["workflow_result"]["executions"]) == 5

    proposal = sub_body["proposed_response"]
    assert proposal is not None
    assert proposal["status"] == "pending_review"
    assert proposal["requires_human_review"] is True
    assert len(proposal["source_references"]) >= 1
    assert proposal["source_references"][0]["sop_id"] == "MW-001"
    assert proposal["source_references"][0]["version_number"] == "1.0"
    assert proposal["source_references"][0]["sop_version_id"] == pub_v1["id"]

    # Cannot edit incident while awaiting human review.
    assert (
        client.put(
            f"/api/incidents/{inc_id}",
            headers=op_headers,
            json={"title": "Attempt Edit While Pending"},
        ).status_code
        == 409
    )

    # Cannot finalize while awaiting human review (gate enforcement).
    assert (
        client.post(f"/api/incidents/{inc_id}/finalize", headers=op_headers).status_code
        == 403
    )

    # Unauthorized roles (Administrator, Incident Operator, Auditor) cannot decide reviews!
    for forbidden_headers in (admin_headers, op_headers, aud_headers):
        assert (
            client.post(
                f"/api/reviews/{inc_id}/decide",
                headers=forbidden_headers,
                json={
                    "decision": "approve",
                    "rationale": "Unauthorized review attempt should fail.",
                },
            ).status_code
            == 403
        )

    # 3. Reviewer sees proposal in queue and approves it with rationale.
    queue_res = client.get("/api/reviews/queue", headers=rev_headers)
    assert queue_res.status_code == 200
    assert any(item["incident"]["id"] == inc_id for item in queue_res.json())

    decide_res = client.post(
        f"/api/reviews/{inc_id}/decide",
        headers=rev_headers,
        json={
            "decision": "approve",
            "rationale": "Proposed steps align with MW-001 v1.0 procedural guidance.",
            "review_notes": "Approved for coordination.",
        },
    )
    assert decide_res.status_code == 200
    assert decide_res.json()["incident"]["status"] == "approved_by_reviewer"
    assert decide_res.json()["review"]["decision"] == "approve"

    # 4. Now Operator can finalize and close!
    fin_res = client.post(f"/api/incidents/{inc_id}/finalize", headers=op_headers)
    assert fin_res.status_code == 200
    assert fin_res.json()["status"] == "finalized"
    assert fin_res.json()["finalized_at"] is not None

    close_res = client.post(f"/api/incidents/{inc_id}/close", headers=op_headers)
    assert close_res.status_code == 200
    assert close_res.json()["status"] == "closed"
    assert close_res.json()["closed_at"] is not None

    # 5. Historical SOP version reference remains intact even after MW-001 v2.0 supersedes v1.0!
    _publish_synthetic_sop(
        client,
        admin_headers,
        sop_code="MW-001",
        version_number="2.0",
        content="Updated v2.0 guidance.",
    )
    wf_res = client.get(f"/api/incidents/{inc_id}/workflows", headers=aud_headers)
    assert wf_res.status_code == 200
    saved_refs = wf_res.json()["proposed_responses"][0]["source_references"]
    assert saved_refs[0]["version_number"] == "1.0"
    assert saved_refs[0]["sop_version_id"] == pub_v1["id"]

    # 6. Chronological timeline and reports summary reflect full lifecycle.
    tl_res = client.get(f"/api/incidents/{inc_id}/timeline", headers=aud_headers)
    assert tl_res.status_code == 200
    event_types = [e["event_type"] for e in tl_res.json()]
    assert "incident.created" in event_types
    assert "incident.submitted" in event_types
    assert "proposal.created" in event_types
    assert "review.approve" in event_types
    assert "incident.finalized" in event_types
    assert "incident.closed" in event_types
    assert any(e["source"] == "agent_execution" for e in tl_res.json())

    rep_res = client.get("/api/reports/summary", headers=aud_headers)
    assert rep_res.status_code == 200
    assert rep_res.json()["total_incidents"] >= 1
    assert rep_res.json()["total_human_reviews"] >= 1


def test_missing_contradictory_and_no_sop_match_scenarios(
    client: TestClient,
    role_headers: dict[RoleName, dict[str, str]],
) -> None:
    op_headers = role_headers[RoleName.INCIDENT_OPERATOR]

    # Scenario A: Missing info + pause_on_needs_info -> needs_information -> clarify -> resubmit.
    missing_inc = client.post(
        "/api/incidents",
        headers=op_headers,
        json={
            "title": "Synthetic Missing Info Case",
            "incident_category": "referral_request",
            "reporter_role": "Advisor",
            "synthetic_subject_alias": "SYNTH-602",
            "narrative_summary": "Synthetic referral inquiry without time or location.",
            "is_synthetic": True,
        },
    ).json()
    sub_missing = client.post(
        f"/api/incidents/{missing_inc['id']}/submit",
        headers=op_headers,
        json={"pause_on_needs_info": True},
    ).json()
    assert sub_missing["incident"]["status"] == "needs_information"
    # No RAG index built -> explicit no-relevant-source state!
    assert (
        sub_missing["workflow_result"]["retrieval_output"]["no_relevant_source"]
        is True
    )
    assert sub_missing["proposed_response"]["source_references"] == []

    # Clarify missing fields while in needs_information and resubmit.
    upd = client.put(
        f"/api/incidents/{missing_inc['id']}",
        headers=op_headers,
        json={
            "reported_at_text": "2026-12-13 16:00",
            "location_context": "Support Desk (Synthetic)",
            "immediate_safety_concern_reported": False,
            "support_requested": "Resource pamphlet",
        },
    )
    assert upd.status_code == 200
    resub = client.post(
        f"/api/incidents/{missing_inc['id']}/submit", headers=op_headers
    )
    assert resub.status_code == 200
    assert resub.json()["incident"]["status"] == "awaiting_human_review"

    # Scenario B: Contradictory intake flags contradiction and requires human review.
    contra_inc = client.post(
        "/api/incidents",
        headers=op_headers,
        json={
            "title": "Synthetic Contradictory Case",
            "incident_category": "distress_report",
            "reported_at_text": "2026-12-13 16:15",
            "location_context": "Office B",
            "reporter_role": "Coordinator",
            "synthetic_subject_alias": "SYNTH-603",
            "narrative_summary": "Reporter called emergency services for an immediate safety concern.",
            "immediate_safety_concern_reported": False,
            "support_requested": "Follow-up",
            "is_synthetic": True,
        },
    ).json()
    sub_contra = client.post(
        f"/api/incidents/{contra_inc['id']}/submit", headers=op_headers
    ).json()
    assert len(sub_contra["workflow_result"]["intake_output"]["contradictory_fields"]) == 1
    assert sub_contra["incident"]["status"] == "awaiting_human_review"


def test_reviewer_rejection_and_revision_request_workflows(
    client: TestClient,
    role_headers: dict[RoleName, dict[str, str]],
) -> None:
    op_headers = role_headers[RoleName.INCIDENT_OPERATOR]
    rev_headers = role_headers[RoleName.REVIEWER]

    # Rejection workflow: rejected proposal CANNOT be finalized, only closed.
    rej_inc = client.post(
        "/api/incidents",
        headers=op_headers,
        json=_create_complete_incident_payload("SYNTH-604"),
    ).json()
    assert (
        client.post(
            f"/api/incidents/{rej_inc['id']}/submit", headers=op_headers
        ).status_code
        == 200
    )
    rej_dec = client.post(
        f"/api/reviews/{rej_inc['id']}/decide",
        headers=rev_headers,
        json={
            "decision": "reject",
            "rationale": "Duplicate synthetic submission; reject proposal.",
        },
    )
    assert rej_dec.status_code == 200
    assert rej_dec.json()["incident"]["status"] == "rejected_by_reviewer"
    assert (
        client.post(
            f"/api/incidents/{rej_inc['id']}/finalize", headers=op_headers
        ).status_code
        == 403
    )
    assert (
        client.post(
            f"/api/incidents/{rej_inc['id']}/close", headers=op_headers
        ).status_code
        == 200
    )

    # Revision workflow: request_revision -> operator updates -> re-run creates v2 -> approve -> finalize.
    rev_inc = client.post(
        "/api/incidents",
        headers=op_headers,
        json=_create_complete_incident_payload("SYNTH-605"),
    ).json()
    assert (
        client.post(
            f"/api/incidents/{rev_inc['id']}/submit", headers=op_headers
        ).status_code
        == 200
    )
    req_rev = client.post(
        f"/api/reviews/{rev_inc['id']}/decide",
        headers=rev_headers,
        json={
            "decision": "request_revision",
            "rationale": "Please add additional operational context before approval.",
        },
    )
    assert req_rev.status_code == 200
    assert req_rev.json()["incident"]["status"] == "revision_requested"

    assert (
        client.put(
            f"/api/incidents/{rev_inc['id']}",
            headers=op_headers,
            json={"additional_context": "Added supervisor callback availability."},
        ).status_code
        == 200
    )
    rerun = client.post(
        f"/api/incidents/{rev_inc['id']}/run-workflow", headers=op_headers
    )
    assert rerun.status_code == 200
    assert rerun.json()["incident"]["status"] == "awaiting_human_review"
    assert rerun.json()["proposed_response"]["version_number"] == 2

    assert (
        client.post(
            f"/api/reviews/{rev_inc['id']}/decide",
            headers=rev_headers,
            json={
                "decision": "approve",
                "rationale": "Revised proposal includes required operational context.",
            },
        ).status_code
        == 200
    )
    assert (
        client.post(
            f"/api/incidents/{rev_inc['id']}/finalize", headers=op_headers
        ).status_code
        == 200
    )


def test_agent_failure_handling_and_operator_resource_scoping(
    client: TestClient,
    role_headers: dict[RoleName, dict[str, str]],
    migrated_session_factory: sessionmaker[Session],
    test_settings: Settings,
) -> None:
    admin_headers = role_headers[RoleName.ADMINISTRATOR]
    op_headers = role_headers[RoleName.INCIDENT_OPERATOR]
    aud_headers = role_headers[RoleName.AUDITOR]

    # Create a second Incident Operator to verify ownership isolation.
    op2_res = client.post(
        "/api/users",
        headers=admin_headers,
        json={
            "email": "operator2.synth@example.org",
            "full_name": "Second Operator",
            "password": "Operator2Pass123!",
            "role": "incident_operator",
        },
    )
    assert op2_res.status_code == 201
    op2_token = client.post(
        "/api/auth/login",
        json={
            "email": "operator2.synth@example.org",
            "password": "Operator2Pass123!",
        },
    ).json()["access_token"]
    op2_headers = {"Authorization": f"Bearer {op2_token}"}

    inc = client.post(
        "/api/incidents",
        headers=op_headers,
        json=_create_complete_incident_payload("SYNTH-606"),
    ).json()

    # Second operator cannot view or edit first operator's incident (403).
    assert (
        client.get(f"/api/incidents/{inc['id']}", headers=op2_headers).status_code
        == 403
    )
    assert (
        client.put(
            f"/api/incidents/{inc['id']}",
            headers=op2_headers,
            json={"title": "Unauthorized edit"},
        ).status_code
        == 403
    )
    # Auditor has read-only access (200 read, 403 write).
    assert (
        client.get(f"/api/incidents/{inc['id']}", headers=aud_headers).status_code
        == 200
    )
    assert (
        client.put(
            f"/api/incidents/{inc['id']}",
            headers=aud_headers,
            json={"title": "Auditor edit blocked"},
        ).status_code
        == 403
    )

    # Agent provider failure transitions incident cleanly to processing_failed and allows retry.
    with migrated_session_factory() as session:
        op_user = get_user_by_email(session, "operator.synth@example.org")
        assert op_user is not None

        def _always_503(_request: httpx.Request) -> httpx.Response:
            return httpx.Response(503, text="provider unavailable")

        broken_provider = GroqProvider(
            settings=Settings(
                llm_provider="groq",
                groq_api_key="gsk_fake_test_key_never_real",
                groq_model="llama-3.3-70b-versatile",
            ),
            http_client=httpx.Client(transport=httpx.MockTransport(_always_503)),
        )
        failed_inc, failed_run, failed_prop = submit_and_process_incident(
            session,
            inc["id"],
            actor=op_user,
            settings=test_settings,
            provider=broken_provider,
            sop_retriever=FAISSSOPRetriever(
                session,
                settings=test_settings,
                embedding_provider=DeterministicHashEmbeddingProvider(),
                storage=LocalFilesystemIndexStorage(test_settings.faiss_index_path),
            ),
        )
        assert failed_inc.status == "processing_failed"
        assert failed_run.error_message is not None
        assert failed_prop is None

    # Retry via API in mock mode recovers cleanly to awaiting_human_review!
    retry_res = client.post(
        f"/api/incidents/{inc['id']}/run-workflow", headers=op_headers
    )
    assert retry_res.status_code == 200
    assert retry_res.json()["incident"]["status"] == "awaiting_human_review"
