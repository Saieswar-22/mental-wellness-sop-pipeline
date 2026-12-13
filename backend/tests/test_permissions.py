"""Unit tests for the server-side RBAC role/permission matrix."""

from __future__ import annotations

import unittest

from app.core.permissions import (
    ROLE_PERMISSIONS,
    SOP_ADMIN_PERMISSIONS,
    Permission,
    RoleName,
    get_role_permissions,
    has_all_permissions,
    has_permission,
)


class RolePermissionMatrixTests(unittest.TestCase):
    """Verify permitted and forbidden actions for every system role."""

    def test_all_roles_defined_in_matrix(self) -> None:
        self.assertEqual(set(ROLE_PERMISSIONS.keys()), set(RoleName))

    def test_administrator_permissions(self) -> None:
        self.assertTrue(
            has_all_permissions(RoleName.ADMINISTRATOR, SOP_ADMIN_PERMISSIONS)
        )
        self.assertTrue(
            has_permission(RoleName.ADMINISTRATOR, Permission.USERS_MANAGE)
        )
        self.assertTrue(
            has_permission(RoleName.ADMINISTRATOR, Permission.SETTINGS_MANAGE)
        )
        self.assertTrue(
            has_permission(RoleName.ADMINISTRATOR, Permission.AUDIT_READ)
        )
        # Separation of duties: SOP administrator cannot approve incident reviews.
        self.assertFalse(
            has_permission(RoleName.ADMINISTRATOR, Permission.REVIEW_DECIDE)
        )

    def test_incident_operator_permissions(self) -> None:
        self.assertTrue(
            has_permission(RoleName.INCIDENT_OPERATOR, Permission.INCIDENT_CREATE)
        )
        self.assertTrue(
            has_permission(RoleName.INCIDENT_OPERATOR, Permission.INCIDENT_SUBMIT)
        )
        self.assertTrue(
            has_permission(
                RoleName.INCIDENT_OPERATOR, Permission.INCIDENT_RUN_WORKFLOW
            )
        )
        self.assertTrue(
            has_permission(RoleName.INCIDENT_OPERATOR, Permission.SOP_READ_PUBLISHED)
        )
        for sop_perm in SOP_ADMIN_PERMISSIONS:
            self.assertFalse(has_permission(RoleName.INCIDENT_OPERATOR, sop_perm))
        self.assertFalse(
            has_permission(RoleName.INCIDENT_OPERATOR, Permission.REVIEW_DECIDE)
        )
        self.assertFalse(
            has_permission(RoleName.INCIDENT_OPERATOR, Permission.AUDIT_READ)
        )

    def test_reviewer_permissions(self) -> None:
        self.assertTrue(
            has_permission(RoleName.REVIEWER, Permission.REVIEW_DECIDE)
        )
        self.assertTrue(
            has_permission(RoleName.REVIEWER, Permission.INCIDENT_READ)
        )
        self.assertTrue(
            has_permission(RoleName.REVIEWER, Permission.SOP_READ_PUBLISHED)
        )
        for sop_perm in SOP_ADMIN_PERMISSIONS:
            self.assertFalse(has_permission(RoleName.REVIEWER, sop_perm))
        self.assertFalse(
            has_permission(RoleName.REVIEWER, Permission.INCIDENT_CREATE)
        )

    def test_auditor_is_strictly_read_only(self) -> None:
        granted = get_role_permissions(RoleName.AUDITOR)
        self.assertIn(Permission.AUDIT_READ, granted)
        self.assertIn(Permission.REPORTS_READ, granted)
        self.assertIn(Permission.SOP_READ_ALL_VERSIONS, granted)
        forbidden = {
            Permission.INCIDENT_CREATE,
            Permission.INCIDENT_UPDATE_OWN,
            Permission.INCIDENT_SUBMIT,
            Permission.INCIDENT_FINALIZE,
            Permission.REVIEW_DECIDE,
            Permission.USERS_MANAGE,
            Permission.SETTINGS_MANAGE,
            *SOP_ADMIN_PERMISSIONS,
        }
        for perm in forbidden:
            self.assertNotIn(perm, granted)


if __name__ == "__main__":
    unittest.main()
