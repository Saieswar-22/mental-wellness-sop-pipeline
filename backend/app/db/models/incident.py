"""ORM models for Incident, ProposedResponse, and HumanReview."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any, Optional

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


def utcnow() -> datetime:
    """Return current UTC timestamp."""
    return datetime.now(timezone.utc)


class Incident(Base):
    """Operational/synthetic incident record governed by the centralized workflow."""

    __tablename__ = "incidents"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    reference_code: Mapped[str] = mapped_column(
        String(40), unique=True, index=True, nullable=False
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    incident_category: Mapped[str] = mapped_column(
        String(100), index=True, nullable=False
    )
    reported_at_text: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    location_context: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    reporter_role: Mapped[str] = mapped_column(String(100), nullable=False)
    synthetic_subject_alias: Mapped[str] = mapped_column(String(100), nullable=False)
    narrative_summary: Mapped[str] = mapped_column(Text, nullable=False)
    immediate_safety_concern_reported: Mapped[Optional[bool]] = mapped_column(
        Boolean, nullable=True
    )
    support_requested: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    additional_context: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_synthetic: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    status: Mapped[str] = mapped_column(String(50), index=True, nullable=False)
    created_by_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    latest_workflow_run_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("workflow_runs.id", ondelete="SET NULL"),
        nullable=True,
    )
    finalized_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    finalized_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    closed_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, index=True, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    proposed_responses: Mapped[list["ProposedResponse"]] = relationship(
        back_populates="incident",
        cascade="all, delete-orphan",
        order_by="ProposedResponse.version_number",
    )
    reviews: Mapped[list["HumanReview"]] = relationship(
        back_populates="incident",
        cascade="all, delete-orphan",
        order_by="HumanReview.decided_at",
    )


class ProposedResponse(Base):
    """Persisted procedural plan and exact SOP citations awaiting human review."""

    __tablename__ = "proposed_responses"
    __table_args__ = (
        UniqueConstraint(
            "incident_id",
            "version_number",
            name="uq_proposed_responses_incident_version",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    incident_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("incidents.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    workflow_run_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("workflow_runs.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    trace_id: Mapped[str] = mapped_column(String(100), index=True, nullable=False)
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(40), index=True, nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    proposed_steps_json: Mapped[list[dict[str, Any]]] = mapped_column(
        JSON, nullable=False
    )
    operational_flags_json: Mapped[list[dict[str, Any]]] = mapped_column(
        JSON, nullable=False
    )
    missing_information_json: Mapped[list[str]] = mapped_column(JSON, nullable=False)
    information_gaps_json: Mapped[list[str]] = mapped_column(JSON, nullable=False)
    assumptions_json: Mapped[list[str]] = mapped_column(JSON, nullable=False)
    uncertainty_notes_json: Mapped[list[str]] = mapped_column(JSON, nullable=False)
    source_references_json: Mapped[list[dict[str, Any]]] = mapped_column(
        JSON, nullable=False
    )
    audit_summary_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    concern_assessment_json: Mapped[Optional[dict[str, Any]]] = mapped_column(
        JSON, nullable=True
    )
    provider: Mapped[str] = mapped_column(String(30), nullable=False)
    model: Mapped[str] = mapped_column(String(100), nullable=False)
    is_simulated: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    requires_human_review: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )

    incident: Mapped["Incident"] = relationship(back_populates="proposed_responses")
    reviews: Mapped[list["HumanReview"]] = relationship(
        back_populates="proposed_response",
        cascade="all, delete-orphan",
        order_by="HumanReview.decided_at",
    )


class HumanReview(Base):
    """Authorized Reviewer decision and mandatory rationale on a ProposedResponse."""

    __tablename__ = "human_reviews"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    incident_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("incidents.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    proposed_response_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("proposed_responses.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    reviewer_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    reviewer_email: Mapped[str] = mapped_column(String(255), nullable=False)
    decision: Mapped[str] = mapped_column(String(40), index=True, nullable=False)
    rationale: Mapped[str] = mapped_column(Text, nullable=False)
    review_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    decided_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, index=True, nullable=False
    )

    incident: Mapped["Incident"] = relationship(back_populates="reviews")
    proposed_response: Mapped["ProposedResponse"] = relationship(
        back_populates="reviews"
    )
