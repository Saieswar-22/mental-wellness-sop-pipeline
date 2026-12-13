"""Server-side Role-Based Access Control (RBAC) matrix and helpers.

SOP lifecycle management is strictly Administrator-only and separated from
incident response review permissions per blueprint Section 4.
"""

from __future__ import annotations

from enum import Enum
from typing import Iterable


class RoleName(str, Enum):
    """Authorized system roles."""

    ADMINISTRATOR = "administrator"
    INCIDENT_OPERATOR = "incident_operator"
    REVIEWER = "reviewer"
    AUDITOR = "auditor"


class Permission(str, Enum):
    """Granular backend authorization permissions."""

    # User & system administration
    USERS_MANAGE = "users:manage"
    SETTINGS_MANAGE = "settings:manage"

    # SOP knowledge management (write/lifecycle is Administrator-only)
    SOP_CREATE = "sop:create"
    SOP_EDIT = "sop:edit"
    SOP_REVIEW = "sop:review"
    SOP_APPROVE = "sop:approve"
    SOP_PUBLISH = "sop:publish"
    SOP_ARCHIVE = "sop:archive"
    SOP_EXPORT_PDF = "sop:export_pdf"
    SOP_READ_PUBLISHED = "sop:read_published"
    SOP_READ_ALL_VERSIONS = "sop:read_all_versions"

    # RAG management
    RAG_MANAGE = "rag:manage"

    # Incident operations & workflow execution
    INCIDENT_CREATE = "incident:create"
    INCIDENT_UPDATE_OWN = "incident:update_own"
    INCIDENT_SUBMIT = "incident:submit"
    INCIDENT_RUN_WORKFLOW = "incident:run_workflow"
    INCIDENT_READ = "incident:read"
    INCIDENT_FINALIZE = "incident:finalize"

    # Human review gate
    REVIEW_DECIDE = "review:decide"

    # Reporting & audit trail
    REPORTS_READ = "reports:read"
    REPORTS_EXPORT = "reports:export"
    AUDIT_READ = "audit:read"


ROLE_PERMISSIONS: dict[RoleName, frozenset[Permission]] = {
    RoleName.ADMINISTRATOR: frozenset(
        {
            Permission.USERS_MANAGE,
            Permission.SETTINGS_MANAGE,
            Permission.SOP_CREATE,
            Permission.SOP_EDIT,
            Permission.SOP_REVIEW,
            Permission.SOP_APPROVE,
            Permission.SOP_PUBLISH,
            Permission.SOP_ARCHIVE,
            Permission.SOP_EXPORT_PDF,
            Permission.SOP_READ_PUBLISHED,
            Permission.SOP_READ_ALL_VERSIONS,
            Permission.RAG_MANAGE,
            Permission.INCIDENT_CREATE,
            Permission.INCIDENT_UPDATE_OWN,
            Permission.INCIDENT_SUBMIT,
            Permission.INCIDENT_RUN_WORKFLOW,
            Permission.INCIDENT_READ,
            Permission.INCIDENT_FINALIZE,
            Permission.REPORTS_READ,
            Permission.REPORTS_EXPORT,
            Permission.AUDIT_READ,
        }
    ),
    RoleName.INCIDENT_OPERATOR: frozenset(
        {
            Permission.SOP_READ_PUBLISHED,
            Permission.INCIDENT_CREATE,
            Permission.INCIDENT_UPDATE_OWN,
            Permission.INCIDENT_SUBMIT,
            Permission.INCIDENT_RUN_WORKFLOW,
            Permission.INCIDENT_READ,
            Permission.INCIDENT_FINALIZE,
        }
    ),
    RoleName.REVIEWER: frozenset(
        {
            Permission.SOP_READ_PUBLISHED,
            Permission.INCIDENT_READ,
            Permission.INCIDENT_FINALIZE,
            Permission.REVIEW_DECIDE,
            Permission.REPORTS_READ,
            Permission.REPORTS_EXPORT,
        }
    ),
    RoleName.AUDITOR: frozenset(
        {
            Permission.SOP_READ_PUBLISHED,
            Permission.SOP_READ_ALL_VERSIONS,
            Permission.INCIDENT_READ,
            Permission.REPORTS_READ,
            Permission.REPORTS_EXPORT,
            Permission.AUDIT_READ,
        }
    ),
}

SOP_ADMIN_PERMISSIONS: frozenset[Permission] = frozenset(
    {
        Permission.SOP_CREATE,
        Permission.SOP_EDIT,
        Permission.SOP_REVIEW,
        Permission.SOP_APPROVE,
        Permission.SOP_PUBLISH,
        Permission.SOP_ARCHIVE,
        Permission.SOP_EXPORT_PDF,
        Permission.RAG_MANAGE,
    }
)


def get_role_permissions(role: RoleName | str) -> frozenset[Permission]:
    """Return the immutable permission set for a given role."""
    resolved = role if isinstance(role, RoleName) else RoleName(role)
    return ROLE_PERMISSIONS[resolved]


def has_permission(role: RoleName | str, permission: Permission) -> bool:
    """Return True when the role grants the requested permission."""
    return permission in get_role_permissions(role)


def has_all_permissions(
    role: RoleName | str, required: Iterable[Permission]
) -> bool:
    """Return True when the role grants every permission in `required`."""
    granted = get_role_permissions(role)
    return all(perm in granted for perm in required)
