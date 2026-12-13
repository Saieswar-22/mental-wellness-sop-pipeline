"""Normalized SOP, version, 14-section, reference, and approval ORM models."""

from __future__ import annotations

import uuid
from datetime import date, datetime, timezone
from typing import Optional

from sqlalchemy import (
    Boolean,
    Date,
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


class SOP(Base):
    """Master controlled SOP record identified by a unique SOP code (e.g. MW-001)."""

    __tablename__ = "sops"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    sop_code: Mapped[str] = mapped_column(
        String(30), unique=True, index=True, nullable=False
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    owner_department: Mapped[str] = mapped_column(String(150), nullable=False)
    is_archived: Mapped[bool] = mapped_column(
        Boolean, default=False, index=True, nullable=False
    )
    created_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    versions: Mapped[list["SOPVersion"]] = relationship(
        back_populates="sop",
        cascade="all, delete-orphan",
        order_by="SOPVersion.created_at",
    )


class SOPVersion(Base):
    """Versioned controlled SOP snapshot with immutable published lifecycle."""

    __tablename__ = "sop_versions"
    __table_args__ = (
        UniqueConstraint(
            "sop_id",
            "version_number",
            name="uq_sop_versions_sop_id_version_number",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    sop_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("sops.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    version_number: Mapped[str] = mapped_column(String(30), nullable=False)
    status: Mapped[str] = mapped_column(String(30), index=True, nullable=False)
    effective_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    review_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    change_summary: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    rag_index_status: Mapped[str] = mapped_column(
        String(30), default="not_indexed", nullable=False
    )
    created_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )
    published_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    archived_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    sop: Mapped["SOP"] = relationship(back_populates="versions")
    sections: Mapped[list["SOPSection"]] = relationship(
        back_populates="sop_version",
        cascade="all, delete-orphan",
        order_by="SOPSection.section_number",
    )
    references: Mapped[list["SOPReference"]] = relationship(
        back_populates="sop_version",
        cascade="all, delete-orphan",
        order_by="SOPReference.created_at",
    )
    approvals: Mapped[list["SOPApproval"]] = relationship(
        back_populates="sop_version",
        cascade="all, delete-orphan",
        order_by="SOPApproval.decided_at",
    )


class SOPSection(Base):
    """Structured section (1..14) belonging to an SOPVersion."""

    __tablename__ = "sop_sections"
    __table_args__ = (
        UniqueConstraint(
            "sop_version_id",
            "section_number",
            name="uq_sop_sections_version_section_number",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    sop_version_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("sop_versions.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    section_number: Mapped[int] = mapped_column(Integer, nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    content: Mapped[str] = mapped_column(Text, default="", nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    sop_version: Mapped["SOPVersion"] = relationship(back_populates="sections")


class SOPReference(Base):
    """Authoritative reference metadata attached to an SOPVersion."""

    __tablename__ = "sop_references"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    sop_version_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("sop_versions.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    publisher: Mapped[str] = mapped_column(String(200), nullable=False)
    publication_date: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    exact_location: Mapped[str] = mapped_column(String(200), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )

    sop_version: Mapped["SOPVersion"] = relationship(back_populates="references")


class SOPApproval(Base):
    """Lifecycle decision and authorization record for an SOPVersion."""

    __tablename__ = "sop_approvals"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    sop_version_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("sop_versions.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    actor_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    actor_email: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    from_status: Mapped[str] = mapped_column(String(30), nullable=False)
    to_status: Mapped[str] = mapped_column(String(30), nullable=False)
    decision: Mapped[str] = mapped_column(String(50), nullable=False)
    comment: Mapped[str] = mapped_column(String(1000), nullable=False)
    decided_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, index=True, nullable=False
    )

    sop_version: Mapped["SOPVersion"] = relationship(back_populates="approvals")
