"""Tests for pre-loading authoritative WHO PFA SOPs into the database and FAISS index."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest
from sqlalchemy import func, select

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from app.core.config import get_settings
from app.db.models import SOP, SOPReference, SOPSection, SOPVersion
from app.db.session import get_engine, get_session_factory
from app.schemas.workflow import SOPStatus
from scripts.seed_knowledge_base import WHO_SOP_DEFINITIONS, seed_who_sops


def test_seed_who_sops_populates_all_eight_and_is_idempotent(
    test_db_url: str,
    migrated_session_factory: object,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Seeding creates 8 published WHO-grounded SOPs with 14 sections each and stays idempotent."""
    _ = migrated_session_factory
    faiss_dir = tmp_path / "faiss_index"
    storage_dir = tmp_path / "storage"
    monkeypatch.setenv("DATABASE_URL", test_db_url)
    monkeypatch.setenv("FAISS_INDEX_PATH", str(faiss_dir))
    monkeypatch.setenv("LOCAL_STORAGE_PATH", str(storage_dir))

    try:
        seed_who_sops(
            test_db_url,
            str(faiss_dir),
            admin_email="admin-seed-test@example.org",
        )
        # Second call must be idempotent (0 new SOPs, same 8 published SOPs)
        seed_who_sops(
            test_db_url,
            str(faiss_dir),
            admin_email="admin-seed-test@example.org",
        )

        get_settings.cache_clear()
        get_engine.cache_clear()
        with get_session_factory()() as db:
            sops = db.scalars(select(SOP).order_by(SOP.sop_code.asc())).all()
            assert [s.sop_code for s in sops] == [
                str(item["sop_code"]) for item in WHO_SOP_DEFINITIONS
            ]
            assert len(sops) == 8

            versions = db.scalars(select(SOPVersion)).all()
            assert len(versions) == 8
            assert all(v.status == SOPStatus.PUBLISHED.value for v in versions)

            section_count = db.scalar(select(func.count(SOPSection.id)))
            assert section_count == 8 * 14

            ref_count = db.scalar(select(func.count(SOPReference.id)))
            assert ref_count == 8
            first_ref = db.scalar(select(SOPReference))
            assert first_ref is not None
            assert "Psychological First Aid" in first_ref.title
            assert "9789241548205" in (first_ref.url or "")

        assert (faiss_dir / "active.json").exists()
    finally:
        get_settings.cache_clear()
        get_engine.cache_clear()
