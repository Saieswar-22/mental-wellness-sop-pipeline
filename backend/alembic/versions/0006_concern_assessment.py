"""Phase 10.4 non-clinical concern assessment on proposed_responses.

Revision ID: 0006_concern_assessment
Revises: 0005_phase6_incident_workflow
Create Date: 2026-12-14
"""

from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0006_concern_assessment"
down_revision: Union[str, Sequence[str], None] = "0005_phase6_incident_workflow"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "proposed_responses",
        sa.Column("concern_assessment_json", sa.JSON(), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("proposed_responses", "concern_assessment_json")
