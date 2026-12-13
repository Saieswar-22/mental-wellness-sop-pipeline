"""Comprehensive API RBAC tests across all four roles."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.core.permissions import RoleName


@pytest.mark.parametrize(
    ("role", "expected_status"),
    [
        (RoleName.ADMINISTRATOR, 200),
        (RoleName.INCIDENT_OPERATOR, 403),
        (RoleName.REVIEWER, 403),
        (RoleName.AUDITOR, 403),
    ],
)
def test_user_management_is_administrator_only(
    client: TestClient,
    role_headers: dict[RoleName, dict[str, str]],
    role: RoleName,
    expected_status: int,
) -> None:
    res = client.get("/api/users", headers=role_headers[role])
    assert res.status_code == expected_status


@pytest.mark.parametrize(
    ("role", "expected_status"),
    [
        (RoleName.ADMINISTRATOR, 200),
        (RoleName.INCIDENT_OPERATOR, 403),
        (RoleName.REVIEWER, 403),
        (RoleName.AUDITOR, 403),
    ],
)
def test_system_settings_is_administrator_only(
    client: TestClient,
    role_headers: dict[RoleName, dict[str, str]],
    role: RoleName,
    expected_status: int,
) -> None:
    res = client.put(
        "/api/settings/jurisdiction",
        headers=role_headers[role],
        json={"value": "CONFIGURABLE_TEST", "description": "Configurable jurisdiction"},
    )
    assert res.status_code == expected_status


@pytest.mark.parametrize(
    ("role", "expected_status"),
    [
        (RoleName.ADMINISTRATOR, 200),
        (RoleName.INCIDENT_OPERATOR, 403),
        (RoleName.REVIEWER, 403),
        (RoleName.AUDITOR, 200),
    ],
)
def test_audit_trail_access_rules(
    client: TestClient,
    role_headers: dict[RoleName, dict[str, str]],
    role: RoleName,
    expected_status: int,
) -> None:
    res = client.get("/api/audit", headers=role_headers[role])
    assert res.status_code == expected_status


@pytest.mark.parametrize(
    ("role", "expected_status"),
    [
        (RoleName.ADMINISTRATOR, 200),
        (RoleName.INCIDENT_OPERATOR, 403),
        (RoleName.REVIEWER, 200),
        (RoleName.AUDITOR, 200),
    ],
)
def test_reports_summary_access_rules(
    client: TestClient,
    role_headers: dict[RoleName, dict[str, str]],
    role: RoleName,
    expected_status: int,
) -> None:
    res = client.get("/api/reports/summary", headers=role_headers[role])
    assert res.status_code == expected_status


def test_published_sops_readable_by_all_roles(
    client: TestClient,
    role_headers: dict[RoleName, dict[str, str]],
) -> None:
    for role in RoleName:
        res = client.get("/api/sops", headers=role_headers[role])
        assert res.status_code == 200
        assert res.json()["scope"] == "published_only"


@pytest.mark.parametrize(
    "forbidden_role",
    [
        RoleName.INCIDENT_OPERATOR,
        RoleName.REVIEWER,
        RoleName.AUDITOR,
    ],
)
def test_non_admin_forbidden_from_all_sop_management_endpoints(
    client: TestClient,
    role_headers: dict[RoleName, dict[str, str]],
    forbidden_role: RoleName,
) -> None:
    headers = role_headers[forbidden_role]

    assert (
        client.post(
            "/api/sops",
            headers=headers,
            json={
                "sop_code": "MW-001",
                "title": "Incident Intake and Registration",
                "owner_department": "Operations",
            },
        ).status_code
        == 403
    )
    assert (
        client.put(
            "/api/sops/MW-001",
            headers=headers,
            json={"version_number": "1.0", "sections": []},
        ).status_code
        == 403
    )
    assert (
        client.post(
            "/api/sops/MW-001/review",
            headers=headers,
            json={"target_status": "review", "comment": "Attempt review"},
        ).status_code
        == 403
    )
    assert (
        client.post(
            "/api/sops/MW-001/approve",
            headers=headers,
            json={"target_status": "approved", "comment": "Attempt approve"},
        ).status_code
        == 403
    )
    assert (
        client.post(
            "/api/sops/MW-001/publish",
            headers=headers,
            json={"target_status": "published", "comment": "Attempt publish"},
        ).status_code
        == 403
    )
    assert (
        client.post(
            "/api/sops/MW-001/archive",
            headers=headers,
            json={"target_status": "archived", "comment": "Attempt archive"},
        ).status_code
        == 403
    )
    assert (
        client.get("/api/sops/MW-001/export-pdf", headers=headers).status_code == 403
    )


def test_administrator_passes_rbac_on_sop_lifecycle_endpoints(
    client: TestClient,
    role_headers: dict[RoleName, dict[str, str]],
) -> None:
    admin_headers = role_headers[RoleName.ADMINISTRATOR]
    create_res = client.post(
        "/api/sops",
        headers=admin_headers,
        json={
            "sop_code": "MW-001",
            "title": "Incident Intake and Registration",
            "owner_department": "Operations",
        },
    )
    assert create_res.status_code == 201
    assert create_res.json()["status"] == "draft"

    edit_res = client.put(
        "/api/sops/MW-001",
        headers=admin_headers,
        json={
            "version_number": "1.0",
            "sections": [
                {
                    "section_number": 7,
                    "title": "Procedure / Workflow",
                    "content": "Synthetic intake procedure for RBAC verification.",
                }
            ],
        },
    )
    assert edit_res.status_code == 200

    assert (
        client.post(
            "/api/sops/MW-001/review",
            headers=admin_headers,
            json={"target_status": "review", "comment": "Submit for review"},
        ).status_code
        == 200
    )
    assert (
        client.post(
            "/api/sops/MW-001/approve",
            headers=admin_headers,
            json={"target_status": "approved", "comment": "Approve reviewed SOP"},
        ).status_code
        == 200
    )
    pub_res = client.post(
        "/api/sops/MW-001/publish",
        headers=admin_headers,
        json={"target_status": "published", "comment": "Publish approved SOP"},
    )
    assert pub_res.status_code == 200
    assert pub_res.json()["status"] == "published"


@pytest.mark.parametrize(
    ("role", "expected_status"),
    [
        (RoleName.ADMINISTRATOR, 403),
        (RoleName.INCIDENT_OPERATOR, 403),
        (RoleName.REVIEWER, 404),
        (RoleName.AUDITOR, 403),
    ],
)
def test_human_review_decision_is_reviewer_only(
    client: TestClient,
    role_headers: dict[RoleName, dict[str, str]],
    role: RoleName,
    expected_status: int,
) -> None:
    res = client.post(
        "/api/reviews/SYNTH-001/decide",
        headers=role_headers[role],
        json={
            "decision": "approve",
            "rationale": "Proposal aligns with published procedural guidance.",
        },
    )
    assert res.status_code == expected_status


@pytest.mark.parametrize(
    ("role", "expected_status"),
    [
        (RoleName.ADMINISTRATOR, 201),
        (RoleName.INCIDENT_OPERATOR, 201),
        (RoleName.REVIEWER, 403),
        (RoleName.AUDITOR, 403),
    ],
)
def test_incident_create_and_workflow_permissions(
    client: TestClient,
    role_headers: dict[RoleName, dict[str, str]],
    role: RoleName,
    expected_status: int,
) -> None:
    res = client.post(
        "/api/incidents",
        headers=role_headers[role],
        json={
            "title": "Synthetic Incident Check",
            "incident_category": "distress_report",
            "reporter_role": "Advisor",
            "synthetic_subject_alias": "SYNTH-009",
            "narrative_summary": "Synthetic narrative for RBAC verification.",
            "is_synthetic": True,
        },
    )
    assert res.status_code == expected_status
