"""Phase 3 agent pipeline: workflow_runs, agent_executions, and agent_outputs.

Revision ID: 0002_phase3_agent_pipeline
Revises: 0001_phase1_foundation
Create Date: 2026-12-13
"""

from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0002_phase3_agent_pipeline"
down_revision: Union[str, Sequence[str], None] = "0001_phase1_foundation"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "workflow_runs",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("trace_id", sa.String(length=100), nullable=False),
        sa.Column("incident_ref", sa.String(length=120), nullable=False),
        sa.Column("incident_id", sa.Uuid(), nullable=True),
        sa.Column("initiated_by_id", sa.Uuid(), nullable=True),
        sa.Column("status", sa.String(length=50), nullable=False),
        sa.Column("provider", sa.String(length=30), nullable=False),
        sa.Column("model", sa.String(length=100), nullable=False),
        sa.Column("is_simulated", sa.Boolean(), nullable=False),
        sa.Column("input_payload", sa.JSON(), nullable=False),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["initiated_by_id"],
            ["users.id"],
            name=op.f("fk_workflow_runs_initiated_by_id_users"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_workflow_runs")),
    )
    op.create_index(
        op.f("ix_workflow_runs_incident_id"),
        "workflow_runs",
        ["incident_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_workflow_runs_incident_ref"),
        "workflow_runs",
        ["incident_ref"],
        unique=False,
    )
    op.create_index(
        op.f("ix_workflow_runs_status"),
        "workflow_runs",
        ["status"],
        unique=False,
    )
    op.create_index(
        op.f("ix_workflow_runs_trace_id"),
        "workflow_runs",
        ["trace_id"],
        unique=True,
    )

    op.create_table(
        "agent_executions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("workflow_run_id", sa.Uuid(), nullable=False),
        sa.Column("trace_id", sa.String(length=100), nullable=False),
        sa.Column("agent_name", sa.String(length=50), nullable=False),
        sa.Column("step_order", sa.Integer(), nullable=False),
        sa.Column("attempt_number", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=30), nullable=False),
        sa.Column("provider", sa.String(length=30), nullable=False),
        sa.Column("model", sa.String(length=100), nullable=False),
        sa.Column("is_simulated", sa.Boolean(), nullable=False),
        sa.Column("error_type", sa.String(length=100), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["workflow_run_id"],
            ["workflow_runs.id"],
            name=op.f("fk_agent_executions_workflow_run_id_workflow_runs"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_agent_executions")),
    )
    op.create_index(
        op.f("ix_agent_executions_agent_name"),
        "agent_executions",
        ["agent_name"],
        unique=False,
    )
    op.create_index(
        op.f("ix_agent_executions_status"),
        "agent_executions",
        ["status"],
        unique=False,
    )
    op.create_index(
        op.f("ix_agent_executions_trace_id"),
        "agent_executions",
        ["trace_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_agent_executions_workflow_run_id"),
        "agent_executions",
        ["workflow_run_id"],
        unique=False,
    )

    op.create_table(
        "agent_outputs",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("agent_execution_id", sa.Uuid(), nullable=False),
        sa.Column("agent_name", sa.String(length=50), nullable=False),
        sa.Column("schema_version", sa.String(length=20), nullable=False),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("requires_human_review", sa.Boolean(), nullable=False),
        sa.Column("output_json", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["agent_execution_id"],
            ["agent_executions.id"],
            name=op.f("fk_agent_outputs_agent_execution_id_agent_executions"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_agent_outputs")),
    )
    op.create_index(
        op.f("ix_agent_outputs_agent_execution_id"),
        "agent_outputs",
        ["agent_execution_id"],
        unique=True,
    )
    op.create_index(
        op.f("ix_agent_outputs_agent_name"),
        "agent_outputs",
        ["agent_name"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_agent_outputs_agent_name"), table_name="agent_outputs")
    op.drop_index(
        op.f("ix_agent_outputs_agent_execution_id"), table_name="agent_outputs"
    )
    op.drop_table("agent_outputs")
    op.drop_index(
        op.f("ix_agent_executions_workflow_run_id"), table_name="agent_executions"
    )
    op.drop_index(op.f("ix_agent_executions_trace_id"), table_name="agent_executions")
    op.drop_index(op.f("ix_agent_executions_status"), table_name="agent_executions")
    op.drop_index(op.f("ix_agent_executions_agent_name"), table_name="agent_executions")
    op.drop_table("agent_executions")
    op.drop_index(op.f("ix_workflow_runs_trace_id"), table_name="workflow_runs")
    op.drop_index(op.f("ix_workflow_runs_status"), table_name="workflow_runs")
    op.drop_index(op.f("ix_workflow_runs_incident_ref"), table_name="workflow_runs")
    op.drop_index(op.f("ix_workflow_runs_incident_id"), table_name="workflow_runs")
    op.drop_table("workflow_runs")
