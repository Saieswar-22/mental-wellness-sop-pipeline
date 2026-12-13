"""Phase 5 RAG: sop_index_jobs, sop_chunks, and retrieved_chunks.

Revision ID: 0004_phase5_rag
Revises: 0003_phase4_sop_management
Create Date: 2026-12-13
"""

from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0004_phase5_rag"
down_revision: Union[str, Sequence[str], None] = "0003_phase4_sop_management"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "sop_index_jobs",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("sop_version_id", sa.Uuid(), nullable=True),
        sa.Column("job_type", sa.String(length=40), nullable=False),
        sa.Column("status", sa.String(length=30), nullable=False),
        sa.Column("index_version", sa.String(length=80), nullable=False),
        sa.Column("embedding_model", sa.String(length=200), nullable=False),
        sa.Column("embedding_dimension", sa.Integer(), nullable=False),
        sa.Column("similarity_metric", sa.String(length=40), nullable=False),
        sa.Column("chunk_count", sa.Integer(), nullable=False),
        sa.Column("triggered_by_id", sa.Uuid(), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["sop_version_id"],
            ["sop_versions.id"],
            name=op.f("fk_sop_index_jobs_sop_version_id_sop_versions"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["triggered_by_id"],
            ["users.id"],
            name=op.f("fk_sop_index_jobs_triggered_by_id_users"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_sop_index_jobs")),
    )
    op.create_index(
        op.f("ix_sop_index_jobs_index_version"),
        "sop_index_jobs",
        ["index_version"],
        unique=False,
    )
    op.create_index(
        op.f("ix_sop_index_jobs_sop_version_id"),
        "sop_index_jobs",
        ["sop_version_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_sop_index_jobs_started_at"),
        "sop_index_jobs",
        ["started_at"],
        unique=False,
    )
    op.create_index(
        op.f("ix_sop_index_jobs_status"),
        "sop_index_jobs",
        ["status"],
        unique=False,
    )

    op.create_table(
        "sop_chunks",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("chunk_id", sa.String(length=150), nullable=False),
        sa.Column("sop_id", sa.Uuid(), nullable=False),
        sa.Column("sop_version_id", sa.Uuid(), nullable=False),
        sa.Column("sop_code", sa.String(length=30), nullable=False),
        sa.Column("sop_title", sa.String(length=200), nullable=False),
        sa.Column("version_number", sa.String(length=30), nullable=False),
        sa.Column("section_number", sa.Integer(), nullable=False),
        sa.Column("section_title", sa.String(length=200), nullable=False),
        sa.Column("page_number", sa.Integer(), nullable=True),
        sa.Column("source_location", sa.String(length=200), nullable=True),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("faiss_position", sa.Integer(), nullable=True),
        sa.Column("index_version", sa.String(length=80), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("content_sha256", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["sop_id"],
            ["sops.id"],
            name=op.f("fk_sop_chunks_sop_id_sops"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["sop_version_id"],
            ["sop_versions.id"],
            name=op.f("fk_sop_chunks_sop_version_id_sop_versions"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_sop_chunks")),
    )
    op.create_index(
        op.f("ix_sop_chunks_chunk_id"), "sop_chunks", ["chunk_id"], unique=True
    )
    op.create_index(
        op.f("ix_sop_chunks_index_version"),
        "sop_chunks",
        ["index_version"],
        unique=False,
    )
    op.create_index(
        op.f("ix_sop_chunks_is_active"), "sop_chunks", ["is_active"], unique=False
    )
    op.create_index(
        op.f("ix_sop_chunks_sop_code"), "sop_chunks", ["sop_code"], unique=False
    )
    op.create_index(
        op.f("ix_sop_chunks_sop_id"), "sop_chunks", ["sop_id"], unique=False
    )
    op.create_index(
        op.f("ix_sop_chunks_sop_version_id"),
        "sop_chunks",
        ["sop_version_id"],
        unique=False,
    )

    op.create_table(
        "retrieved_chunks",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("trace_id", sa.String(length=100), nullable=False),
        sa.Column("sop_chunk_id", sa.Uuid(), nullable=True),
        sa.Column("sop_code", sa.String(length=30), nullable=False),
        sa.Column("sop_version_id", sa.Uuid(), nullable=True),
        sa.Column("version_number", sa.String(length=30), nullable=False),
        sa.Column("section_number", sa.Integer(), nullable=True),
        sa.Column("section_title", sa.String(length=200), nullable=False),
        sa.Column("page_number", sa.Integer(), nullable=True),
        sa.Column("chunk_id", sa.String(length=150), nullable=False),
        sa.Column("similarity_score", sa.Float(), nullable=False),
        sa.Column("index_version", sa.String(length=80), nullable=False),
        sa.Column("retrieved_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["sop_chunk_id"],
            ["sop_chunks.id"],
            name=op.f("fk_retrieved_chunks_sop_chunk_id_sop_chunks"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_retrieved_chunks")),
    )
    op.create_index(
        op.f("ix_retrieved_chunks_retrieved_at"),
        "retrieved_chunks",
        ["retrieved_at"],
        unique=False,
    )
    op.create_index(
        op.f("ix_retrieved_chunks_trace_id"),
        "retrieved_chunks",
        ["trace_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_retrieved_chunks_trace_id"), table_name="retrieved_chunks")
    op.drop_index(
        op.f("ix_retrieved_chunks_retrieved_at"), table_name="retrieved_chunks"
    )
    op.drop_table("retrieved_chunks")
    op.drop_index(op.f("ix_sop_chunks_sop_version_id"), table_name="sop_chunks")
    op.drop_index(op.f("ix_sop_chunks_sop_id"), table_name="sop_chunks")
    op.drop_index(op.f("ix_sop_chunks_sop_code"), table_name="sop_chunks")
    op.drop_index(op.f("ix_sop_chunks_is_active"), table_name="sop_chunks")
    op.drop_index(op.f("ix_sop_chunks_index_version"), table_name="sop_chunks")
    op.drop_index(op.f("ix_sop_chunks_chunk_id"), table_name="sop_chunks")
    op.drop_table("sop_chunks")
    op.drop_index(op.f("ix_sop_index_jobs_status"), table_name="sop_index_jobs")
    op.drop_index(op.f("ix_sop_index_jobs_started_at"), table_name="sop_index_jobs")
    op.drop_index(
        op.f("ix_sop_index_jobs_sop_version_id"), table_name="sop_index_jobs"
    )
    op.drop_index(
        op.f("ix_sop_index_jobs_index_version"), table_name="sop_index_jobs"
    )
    op.drop_table("sop_index_jobs")
