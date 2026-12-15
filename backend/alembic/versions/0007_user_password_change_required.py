"""Require password rotation on first login for bootstrapped production users.

Revision ID: 0007_must_change_password
Revises: 0006_concern_assessment
Create Date: 2026-12-15
"""

from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0007_must_change_password"
down_revision: Union[str, Sequence[str], None] = "0006_concern_assessment"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column(
            "must_change_password",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
    )


def downgrade() -> None:
    op.drop_column("users", "must_change_password")
