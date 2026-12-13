"""Phase 4 SOP management: sops, sop_versions, sop_sections, sop_references, sop_approvals.

Revision ID: 0003_phase4_sop_management
Revises: 0002_phase3_agent_pipeline
Create Date: 2026-12-13
"""

from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0003_phase4_sop_management"
down_revision: Union[str, Sequence[str], None] = "0002_phase3_agent_pipeline"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "sops",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("sop_code", sa.String(length=30), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("owner_department", sa.String(length=150), nullable=False),
        sa.Column("is_archived", sa.Boolean(), nullable=False),
        sa.Column("created_by_id", sa.Uuid(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["created_by_id"],
            ["users.id"],
            name=op.f("fk_sops_created_by_id_users"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_sops")),
    )
    op.create_index(op.f("ix_sops_is_archived"), "sops", ["is_archived"], unique=False)
    op.create_index(op.f("ix_sops_sop_code"), "sops", ["sop_code"], unique=True)

    op.create_table(
        "sop_versions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("sop_id", sa.Uuid(), nullable=False),
        sa.Column("version_number", sa.String(length=30), nullable=False),
        sa.Column("status", sa.String(length=30), nullable=False),
        sa.Column("effective_date", sa.Date(), nullable=True),
        sa.Column("review_date", sa.Date(), nullable=True),
        sa.Column("change_summary", sa.String(length=500), nullable=True),
        sa.Column("rag_index_status", sa.String(length=30), nullable=False),
        sa.Column("created_by_id", sa.Uuid(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("archived_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["created_by_id"],
            ["users.id"],
            name=op.f("fk_sop_versions_created_by_id_users"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["sop_id"],
            ["sops.id"],
            name=op.f("fk_sop_versions_sop_id_sops"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_sop_versions")),
        sa.UniqueConstraint(
            "sop_id",
            "version_number",
            name="uq_sop_versions_sop_id_version_number",
        ),
    )
    op.create_index(op.f("ix_sop_versions_sop_id"), "sop_versions", ["sop_id"], unique=False)
    op.create_index(op.f("ix_sop_versions_status"), "sop_versions", ["status"], unique=False)

    op.create_table(
        "sop_sections",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("sop_version_id", sa.Uuid(), nullable=False),
        sa.Column("section_number", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["sop_version_id"],
            ["sop_versions.id"],
            name=op.f("fk_sop_sections_sop_version_id_sop_versions"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_sop_sections")),
        sa.UniqueConstraint(
            "sop_version_id",
            "section_number",
            name="uq_sop_sections_version_section_number",
        ),
    )
    op.create_index(
        op.f("ix_sop_sections_sop_version_id"),
        "sop_sections",
        ["sop_version_id"],
        unique=False,
    )

    op.create_table(
        "sop_references",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("sop_version_id", sa.Uuid(), nullable=False),
        sa.Column("title", sa.String(length=300), nullable=False),
        sa.Column("publisher", sa.String(length=200), nullable=False),
        sa.Column("publication_date", sa.String(length=50), nullable=True),
        sa.Column("url", sa.String(length=500), nullable=True),
        sa.Column("exact_location", sa.String(length=200), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["sop_version_id"],
            ["sop_versions.id"],
            name=op.f("fk_sop_references_sop_version_id_sop_versions"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_sop_references")),
    )
    op.create_index(
        op.f("ix_sop_references_sop_version_id"),
        "sop_references",
        ["sop_version_id"],
        unique=False,
    )

    op.create_table(
        "sop_approvals",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("sop_version_id", sa.Uuid(), nullable=False),
        sa.Column("actor_id", sa.Uuid(), nullable=True),
        sa.Column("actor_email", sa.String(length=255), nullable=True),
        sa.Column("from_status", sa.String(length=30), nullable=False),
        sa.Column("to_status", sa.String(length=30), nullable=False),
        sa.Column("decision", sa.String(length=50), nullable=False),
        sa.Column("comment", sa.String(length=1000), nullable=False),
        sa.Column("decided_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["actor_id"],
            ["users.id"],
            name=op.f("fk_sop_approvals_actor_id_users"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["sop_version_id"],
            ["sop_versions.id"],
            name=op.f("fk_sop_approvals_sop_version_id_sop_versions"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_sop_approvals")),
    )
    op.create_index(
        op.f("ix_sop_approvals_decided_at"),
        "sop_approvals",
        ["decided_at"],
        unique=False,
    )
    op.create_index(
        op.f("ix_sop_approvals_sop_version_id"),
        "sop_approvals",
        ["sop_version_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_sop_approvals_sop_version_id"), table_name="sop_approvals")
    op.drop_index(op.f("ix_sop_approvals_decided_at"), table_name="sop_approvals")
    op.drop_table("sop_approvals")
    op.drop_index(
        op.f("ix_sop_references_sop_version_id"), table_name="sop_references"
    )
    op.drop_table("sop_references")
    op.drop_index(op.f("ix_sop_sections_sop_version_id"), table_name="sop_sections")
    op.drop_table("sop_sections")
    op.drop_index(op.f("ix_sop_versions_status"), table_name="sop_versions")
    op.drop_index(op.f("ix_sop_versions_sop_id"), table_name="sop_versions")
    op.drop_table("sop_versions")
    op.drop_index(op.f("ix_sops_sop_code"), table_name="sops")
    op.drop_index(op.f("ix_sops_is_archived"), table_name="sops")
    op.drop_table("sops")
