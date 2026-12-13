"""Comprehensive tests for Phase 4 controlled SOP management, immutability, PDF export, and RBAC."""

from __future__ import annotations

import pymupdf
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.agents.sop_retrieval_agent import SOPRetrievalAgent
from app.core.permissions import RoleName
from app.db.models.audit import AuditEvent
from app.providers.mock_provider import DeterministicMockProvider
from app.schemas.pipeline import SOPRetrievalAgentInput
from app.schemas.sop import STANDARD_SOP_SECTIONS
from app.services.sop_service import get_published_sop_passages


def _create_and_populate_draft(
    client: TestClient,
    admin_headers: dict[str, str],
    sop_code: str = "MW-001",
) -> dict:
    create_res = client.post(
        "/api/sops",
        headers=admin_headers,
        json={
            "sop_code": sop_code,
            "title": "Incident Intake and Registration",
            "owner_department": "Student Support Operations (Configurable)",
        },
    )
    assert create_res.status_code == 201, create_res.text
    created = create_res.json()
    assert len(created["sections"]) == 14
    assert [s["title"] for s in created["sections"]] == list(STANDARD_SOP_SECTIONS)

    edit_res = client.put(
        f"/api/sops/{sop_code}",
        headers=admin_headers,
        json={
            "version_number": "1.0",
            "effective_date": "2026-12-15",
            "review_date": "2027-12-15",
            "change_summary": "Initial synthetic operational guidance draft.",
            "sections": [
                {
                    "section_number": 2,
                    "title": "Purpose",
                    "content": "Provide non-clinical intake documentation steps for authorized staff.",
                },
                {
                    "section_number": 7,
                    "title": "Procedure / Workflow",
                    "content": (
                        "1. Record synthetic operational metadata.\n"
                        "2. Flag missing fields for follow-up.\n"
                        "3. Route distress_report cases through human review."
                    ),
                },
            ],
            "references": [
                {
                    "title": "Psychological First Aid: Guide for Field Workers",
                    "publisher": "World Health Organization",
                    "publication_date": "2011",
                    "url": "https://www.who.int/publications/i/item/9789241548205",
                    "exact_location": "Pending page verification (synthetic demo ref)",
                }
            ],
        },
    )
    assert edit_res.status_code == 200, edit_res.text
    return edit_res.json()


def test_sop_creation_validation_and_duplicate_code(
    client: TestClient,
    role_headers: dict[RoleName, dict[str, str]],
) -> None:
    admin_headers = role_headers[RoleName.ADMINISTRATOR]
    draft = _create_and_populate_draft(client, admin_headers, "MW-001")
    assert draft["sop_code"] == "MW-001"
    assert draft["status"] == "draft"
    assert len(draft["references"]) == 1

    dup = client.post(
        "/api/sops",
        headers=admin_headers,
        json={
            "sop_code": "MW-001",
            "title": "Duplicate",
            "owner_department": "Operations",
        },
    )
    assert dup.status_code == 409

    # Submitting a completely empty draft for review fails validation (422).
    empty_res = client.post(
        "/api/sops",
        headers=admin_headers,
        json={
            "sop_code": "MW-002",
            "title": "Initial Concern Assessment",
            "owner_department": "Operations",
        },
    )
    assert empty_res.status_code == 201
    empty_review = client.post(
        "/api/sops/MW-002/review",
        headers=admin_headers,
        json={"target_status": "review", "comment": "Attempt blank review"},
    )
    assert empty_review.status_code == 422


def test_sop_full_lifecycle_immutability_and_version_branching(
    client: TestClient,
    role_headers: dict[RoleName, dict[str, str]],
    migrated_session_factory: sessionmaker[Session],
) -> None:
    admin_headers = role_headers[RoleName.ADMINISTRATOR]
    v1_draft = _create_and_populate_draft(client, admin_headers, "MW-003")
    v1_id = v1_draft["id"]

    # Cannot skip review directly from Draft -> Published.
    skip = client.post(
        "/api/sops/MW-003/publish",
        headers=admin_headers,
        json={"target_status": "published", "comment": "Skip review"},
    )
    assert skip.status_code == 409

    # Draft -> Review -> Draft (return) -> Review -> Approved -> Published
    r1 = client.post(
        "/api/sops/MW-003/review",
        headers=admin_headers,
        json={"target_status": "review", "comment": "Ready for administrative review."},
    )
    assert r1.status_code == 200
    assert r1.json()["status"] == "review"

    ret = client.post(
        "/api/sops/MW-003/approve",
        headers=admin_headers,
        json={"target_status": "draft", "comment": "Add escalation note first."},
    )
    assert ret.status_code == 200
    assert ret.json()["status"] == "draft"

    # Update sections via /api/sop-versions/{id}/sections while in draft.
    sec_res = client.put(
        f"/api/sop-versions/{v1_id}/sections",
        headers=admin_headers,
        json=[
            {
                "section_number": 8,
                "title": "Decision Points and Escalation",
                "content": "Escalate immediate concerns to on-duty coordinator.",
            }
        ],
    )
    assert sec_res.status_code == 200
    sec8 = next(s for s in sec_res.json()["sections"] if s["section_number"] == 8)
    assert "on-duty coordinator" in sec8["content"]

    assert (
        client.post(
            "/api/sops/MW-003/review",
            headers=admin_headers,
            json={"target_status": "review", "comment": "Resubmitting with section 8."},
        ).status_code
        == 200
    )
    assert (
        client.post(
            "/api/sops/MW-003/approve",
            headers=admin_headers,
            json={"target_status": "approved", "comment": "Approved by admin."},
        ).status_code
        == 200
    )
    pub_res = client.post(
        "/api/sops/MW-003/publish",
        headers=admin_headers,
        json={"target_status": "published", "comment": "Published for workflow use."},
    )
    assert pub_res.status_code == 200
    pub_data = pub_res.json()
    assert pub_data["status"] == "published"
    assert pub_data["published_at"] is not None
    assert len(pub_data["approvals"]) == 5

    # Published version is strictly immutable.
    assert (
        client.put(
            "/api/sops/MW-003",
            headers=admin_headers,
            json={"version_number": "1.0", "change_summary": "Mutate published"},
        ).status_code
        == 409
    )
    assert (
        client.put(
            f"/api/sop-versions/{v1_id}/sections",
            headers=admin_headers,
            json=[{"section_number": 2, "title": "Purpose", "content": "Tamper"}],
        ).status_code
        == 409
    )
    assert (
        client.post(
            f"/api/sop-references/{v1_id}",
            headers=admin_headers,
            json={
                "title": "Blocked Ref",
                "publisher": "Org",
                "exact_location": "p.1",
            },
        ).status_code
        == 409
    )

    # Editing a published SOP with a new version number creates a new draft (v2.0)
    # cloning prior sections & references, while v1.0 remains published.
    v2_draft_res = client.put(
        "/api/sops/MW-003",
        headers=admin_headers,
        json={
            "version_number": "2.0",
            "change_summary": "Annual procedural update.",
            "sections": [
                {
                    "section_number": 7,
                    "title": "Procedure / Workflow",
                    "content": "Updated v2.0 workflow instructions.",
                }
            ],
        },
    )
    assert v2_draft_res.status_code == 200
    v2_data = v2_draft_res.json()
    assert v2_data["status"] == "draft"
    assert v2_data["version_number"] == "2.0"
    assert len(v2_data["references"]) == 1  # Cloned from v1.0
    v2_sec8 = next(s for s in v2_data["sections"] if s["section_number"] == 8)
    assert "on-duty coordinator" in v2_sec8["content"]  # Cloned from v1.0

    # Active published SOP list still shows v1.0 until v2.0 is published.
    pub_list = client.get(
        "/api/sops", headers=role_headers[RoleName.INCIDENT_OPERATOR]
    )
    assert pub_list.status_code == 200
    assert pub_list.json()["items"][0]["version_number"] == "1.0"

    # Publish v2.0 -> automatically supersedes v1.0 to archived while preserving v1.0.
    assert (
        client.post(
            "/api/sops/MW-003/review",
            headers=admin_headers,
            json={"target_status": "review", "comment": "Review v2.0"},
        ).status_code
        == 200
    )
    assert (
        client.post(
            "/api/sops/MW-003/approve",
            headers=admin_headers,
            json={"target_status": "approved", "comment": "Approve v2.0"},
        ).status_code
        == 200
    )
    assert (
        client.post(
            "/api/sops/MW-003/publish",
            headers=admin_headers,
            json={"target_status": "published", "comment": "Publish v2.0"},
        ).status_code
        == 200
    )

    # Historical v1.0 remains accessible via /api/sop-versions/{v1_id} as archived.
    v1_hist = client.get(
        f"/api/sop-versions/{v1_id}",
        headers=role_headers[RoleName.INCIDENT_OPERATOR],
    )
    assert v1_hist.status_code == 200
    assert v1_hist.json()["status"] == "archived"

    # Archiving v2.0 removes MW-003 from active published SOPs and retrieval passages.
    arch = client.post(
        "/api/sops/MW-003/archive",
        headers=admin_headers,
        json={"target_status": "archived", "comment": "Retire MW-003."},
    )
    assert arch.status_code == 200
    assert arch.json()["status"] == "archived"

    pub_after_arch = client.get(
        "/api/sops", headers=role_headers[RoleName.REVIEWER]
    )
    assert pub_after_arch.json()["items"] == []

    with migrated_session_factory() as session:
        assert get_published_sop_passages(session) == []
        actions = {
            ev.action for ev in session.scalars(select(AuditEvent)).all()
        }
        assert {
            "sop.created",
            "sop.draft_updated",
            "sop.sections_updated",
            "sop.submitted_for_review",
            "sop.returned_to_draft",
            "sop.approved",
            "sop.published",
            "sop.archived",
        }.issubset(actions)


def test_reference_add_delete_and_pdf_export_multi_page(
    client: TestClient,
    role_headers: dict[RoleName, dict[str, str]],
    migrated_session_factory: sessionmaker[Session],
) -> None:
    admin_headers = role_headers[RoleName.ADMINISTRATOR]
    draft = _create_and_populate_draft(client, admin_headers, "MW-004")
    version_id = draft["id"]

    add_ref = client.post(
        f"/api/sop-references/{version_id}",
        headers=admin_headers,
        json={
            "title": "Synthetic Organizational Governance Policy",
            "publisher": "Operations Committee",
            "publication_date": "2026-01-10",
            "url": "https://example.org/policy",
            "exact_location": "Section 4.2, p. 11",
        },
    )
    assert add_ref.status_code == 201
    ref_id = add_ref.json()["id"]

    # Non-admin cannot add or delete references.
    assert (
        client.delete(
            f"/api/sop-references/{ref_id}",
            headers=role_headers[RoleName.REVIEWER],
        ).status_code
        == 403
    )

    assert (
        client.delete(
            f"/api/sop-references/{ref_id}",
            headers=admin_headers,
        ).status_code
        == 204
    )

    # Populate substantial content across sections to verify multi-page PDF formatting.
    long_sections = [
        {
            "section_number": idx,
            "title": STANDARD_SOP_SECTIONS[idx - 1],
            "content": (
                f"Controlled synthetic guidance paragraph for section {idx} ({STANDARD_SOP_SECTIONS[idx - 1]}). "
                + ("Procedural verification detail. " * 25)
            ),
        }
        for idx in range(1, 15)
    ]
    assert (
        client.put(
            f"/api/sop-versions/{version_id}/sections",
            headers=admin_headers,
            json=long_sections,
        ).status_code
        == 200
    )

    assert (
        client.post(
            "/api/sops/MW-004/review",
            headers=admin_headers,
            json={"target_status": "review", "comment": "Submit MW-004"},
        ).status_code
        == 200
    )
    assert (
        client.post(
            "/api/sops/MW-004/approve",
            headers=admin_headers,
            json={"target_status": "approved", "comment": "Approve MW-004"},
        ).status_code
        == 200
    )
    assert (
        client.post(
            "/api/sops/MW-004/publish",
            headers=admin_headers,
            json={"target_status": "published", "comment": "Publish MW-004"},
        ).status_code
        == 200
    )

    # Export PDF as Administrator.
    pdf_res = client.get("/api/sops/MW-004/export-pdf", headers=admin_headers)
    assert pdf_res.status_code == 200
    assert pdf_res.headers["content-type"] == "application/pdf"
    assert pdf_res.content[:4] == b"%PDF"

    doc = pymupdf.open(stream=pdf_res.content, filetype="pdf")
    assert len(doc) >= 2
    full_text = "\n".join(page.get_text() for page in doc)
    assert "MW-004" in full_text
    assert "Incident Intake and Registration" in full_text
    assert "Page 1 of" in full_text
    assert "14. Approval and Authorization" in full_text
    assert "Psychological First Aid" in full_text
    doc.close()

    # Verify SOPRetrievalAgent can consume published passages from DB cleanly.
    with migrated_session_factory() as session:
        passages = get_published_sop_passages(session)
        assert len(passages) == 14
        retrieval = SOPRetrievalAgent(DeterministicMockProvider()).run(
            SOPRetrievalAgentInput(
                query="Approval Authorization Workflow",
                incident_category="distress_report",
                available_passages=passages,
            )
        )
        assert retrieval.no_relevant_source is False
        assert any(p.reference.sop_id == "MW-004" for p in retrieval.passages)


@pytest.mark.parametrize(
    "role",
    [
        RoleName.INCIDENT_OPERATOR,
        RoleName.REVIEWER,
        RoleName.AUDITOR,
    ],
)
def test_role_boundaries_for_draft_visibility_and_version_history(
    client: TestClient,
    role_headers: dict[RoleName, dict[str, str]],
    role: RoleName,
) -> None:
    admin_headers = role_headers[RoleName.ADMINISTRATOR]
    draft = _create_and_populate_draft(client, admin_headers, "MW-005")
    draft_id = draft["id"]

    all_versions_res = client.get(
        "/api/sops/all-versions", headers=role_headers[role]
    )
    history_res = client.get(
        "/api/sops/MW-005/versions", headers=role_headers[role]
    )
    draft_version_res = client.get(
        f"/api/sop-versions/{draft_id}", headers=role_headers[role]
    )

    if role == RoleName.AUDITOR:
        assert all_versions_res.status_code == 200
        assert history_res.status_code == 200
        assert draft_version_res.status_code == 200
        # Auditor still cannot create, edit, or export PDFs.
        assert (
            client.get("/api/sops/MW-005/export-pdf", headers=role_headers[role]).status_code
            == 403
        )
    else:
        assert all_versions_res.status_code == 403
        assert history_res.status_code == 403
        assert draft_version_res.status_code == 403
        assert (
            client.get("/api/sops/MW-005", headers=role_headers[role]).status_code
            == 404
        )
