"""Phase 6 incident workflow: incidents, proposed_responses, and human_reviews.

Revision ID: 0005_phase6_incident_workflow
Revises: 0004_phase5_rag
Create Date: 2026-12-13
"""

from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0005_phase6_incident_workflow"
down_revision: Union[str, Sequence[str], None] = "0004_phase5_rag"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "incidents",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("reference_code", sa.String(length=40), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("incident_category", sa.String(length=100), nullable=False),
        sa.Column("reported_at_text", sa.String(length=100), nullable=True),
        sa.Column("location_context", sa.String(length=200), nullable=True),
        sa.Column("reporter_role", sa.String(length=100), nullable=False),
        sa.Column("synthetic_subject_alias", sa.String(length=100), nullable=False),
        sa.Column("narrative_summary", sa.Text(), nullable=False),
        sa.Column("immediate_safety_concern_reported", sa.Boolean(), nullable=True),
        sa.Column("support_requested", sa.String(length=500), nullable=True),
        sa.Column("additional_context", sa.Text(), nullable=True),
        sa.Column("is_synthetic", sa.Boolean(), nullable=False),
        sa.Column("status", sa.String(length=50), nullable=False),
        sa.Column("created_by_id", sa.Uuid(), nullable=False),
        sa.Column("latest_workflow_run_id", sa.Uuid(), nullable=True),
        sa.Column("finalized_by_id", sa.Uuid(), nullable=True),
        sa.Column("finalized_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("closed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["created_by_id"],
            ["users.id"],
            name=op.f("fk_incidents_created_by_id_users"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["finalized_by_id"],
            ["users.id"],
            name=op.f("fk_incidents_finalized_by_id_users"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["latest_workflow_run_id"],
            ["workflow_runs.id"],
            name=op.f("fk_incidents_latest_workflow_run_id_workflow_runs"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_incidents")),
    )
    op.create_index(
        op.f("ix_incidents_created_at"), "incidents", ["created_at"], unique=False
    )
    op.create_index(
        op.f("ix_incidents_created_by_id"), "incidents", ["created_by_id"], unique=False
    )
    op.create_index(
        op.f("ix_incidents_incident_category"),
        "incidents",
        ["incident_category"],
        unique=False,
    )
    op.create_index(
        op.f("ix_incidents_reference_code"),
        "incidents",
        ["reference_code"],
        unique=True,
    )
    op.create_index(
        op.f("ix_incidents_status"), "incidents", ["status"], unique=False
    )

    op.create_table(
        "proposed_responses",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("incident_id", sa.Uuid(), nullable=False),
        sa.Column("workflow_run_id", sa.Uuid(), nullable=False),
        sa.Column("trace_id", sa.String(length=100), nullable=False),
        sa.Column("version_number", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=40), nullable=False),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("proposed_steps_json", sa.JSON(), nullable=False),
        sa.Column("operational_flags_json", sa.JSON(), nullable=False),
        sa.Column("missing_information_json", sa.JSON(), nullable=False),
        sa.Column("information_gaps_json", sa.JSON(), nullable=False),
        sa.Column("assumptions_json", sa.JSON(), nullable=False),
        sa.Column("uncertainty_notes_json", sa.JSON(), nullable=False),
        sa.Column("source_references_json", sa.JSON(), nullable=False),
        sa.Column("audit_summary_json", sa.JSON(), nullable=False),
        sa.Column("provider", sa.String(length=30), nullable=False),
        sa.Column("model", sa.String(length=100), nullable=False),
        sa.Column("is_simulated", sa.Boolean(), nullable=False),
        sa.Column("requires_human_review", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["incident_id"],
            ["incidents.id"],
            name=op.f("fk_proposed_responses_incident_id_incidents"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["workflow_run_id"],
            ["workflow_runs.id"],
            name=op.f("fk_proposed_responses_workflow_run_id_workflow_runs"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_proposed_responses")),
        sa.UniqueConstraint(
            "incident_id",
            "version_number",
            name="uq_proposed_responses_incident_version",
        ),
    )
    op.create_index(
        op.f("ix_proposed_responses_incident_id"),
        "proposed_responses",
        ["incident_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_proposed_responses_status"),
        "proposed_responses",
        ["status"],
        unique=False,
    )
    op.create_index(
        op.f("ix_proposed_responses_trace_id"),
        "proposed_responses",
        ["trace_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_proposed_responses_workflow_run_id"),
        "proposed_responses",
        ["workflow_run_id"],
        unique=False,
    )

    op.create_table(
        "human_reviews",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("incident_id", sa.Uuid(), nullable=False),
        sa.Column("proposed_response_id", sa.Uuid(), nullable=False),
        sa.Column("reviewer_id", sa.Uuid(), nullable=False),
        sa.Column("reviewer_email", sa.String(length=255), nullable=False),
        sa.Column("decision", sa.String(length=40), nullable=False),
        sa.Column("rationale", sa.Text(), nullable=False),
        sa.Column("review_notes", sa.Text(), nullable=True),
        sa.Column("decided_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["incident_id"],
            ["incidents.id"],
            name=op.f("fk_human_reviews_incident_id_incidents"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["proposed_response_id"],
            ["proposed_responses.id"],
            name=op.f("fk_human_reviews_proposed_response_id_proposed_responses"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["reviewer_id"],
            ["users.id"],
            name=op.f("fk_human_reviews_reviewer_id_users"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_human_reviews")),
    )
    op.create_index(
        op.f("ix_human_reviews_decided_at"),
        "human_reviews",
        ["decided_at"],
        unique=False,
    )
    op.create_index(
        op.f("ix_human_reviews_decision"), "human_reviews", ["decision"], unique=False
    )
    op.create_index(
        op.f("ix_human_reviews_incident_id"),
        "human_reviews",
        ["incident_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_human_reviews_proposed_response_id"),
        "human_reviews",
        ["proposed_response_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_human_reviews_reviewer_id"),
        "human_reviews",
        ["reviewer_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_human_reviews_reviewer_id"), table_name="human_reviews")
    op.drop_index(
        op.f("ix_human_reviews_proposed_response_id"), table_name="human_reviews"
    )
    op.drop_index(op.f("ix_human_reviews_incident_id"), table_name="human_reviews")
    op.drop_index(op.f("ix_human_reviews_decision"), table_name="human_reviews")
    op.drop_index(op.f("ix_human_reviews_decided_at"), table_name="human_reviews")
    op.drop_table("human_reviews")
    op.drop_index(
        op.f("ix_proposed_responses_workflow_run_id"), table_name="proposed_responses"
    )
    op.drop_index(
        op.f("ix_proposed_responses_trace_id"), table_name="proposed_responses"
    )
    op.drop_index(
        op.f("ix_proposed_responses_status"), table_name="proposed_responses"
    )
    op.drop_index(
        op.f("ix_proposed_responses_incident_id"), table_name="proposed_responses"
    )
    op.drop_table("proposed_responses")
    op.drop_index(op.f("ix_incidents_status"), table_name="incidents")
    op.drop_index(op.f("ix_incidents_reference_code"), table_name="incidents")
    op.drop_index(op.f("ix_incidents_incident_category"), table_name="incidents")
    op.drop_index(op.f("ix_incidents_created_by_id"), table_name="incidents")
    op.drop_index(op.f("ix_incidents_created_at"), table_name="incidents")
    op.drop_table("incidents")
