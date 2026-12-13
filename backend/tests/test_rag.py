"""Comprehensive Phase 5 RAG tests: chunking, FAISS persistence, published-only indexing, retrieval, and RBAC."""

from __future__ import annotations

from pathlib import Path
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.agents.sop_retrieval_agent import SOPRetrievalAgent
from app.core.config import Settings
from app.core.permissions import RoleName
from app.db.models.rag import RetrievedChunk, SOPChunk, SOPIndexJob
from app.db.models.sop import SOPVersion
from app.orchestration.orchestrator import PipelineOrchestrator
from app.providers.mock_provider import DeterministicMockProvider
from app.rag.chunking import chunk_published_sop_version, extract_pdf_pages
from app.rag.embeddings import (
    DeterministicHashEmbeddingProvider,
    EmbeddingModelUnavailableError,
    SentenceTransformerEmbeddingProvider,
    _load_sentence_transformer,
)
from app.rag.ingestion import ingest_published_sops
from app.rag.retrieval import FAISSSOPRetriever
from app.rag.storage import LocalFilesystemIndexStorage
from app.rag.vector_store import FAISSVectorStore
from app.schemas.incident import IncidentCreate
from app.schemas.pipeline import SOPRetrievalAgentInput
from app.schemas.workflow import IncidentStatus
from app.services.sop_pdf_service import render_sop_version_pdf
from app.services.sop_service import get_sop_version_by_id, to_version_detail


def _create_sop_with_status(
    client: TestClient,
    admin_headers: dict[str, str],
    *,
    sop_code: str,
    title: str,
    purpose: str,
    procedure: str,
    target_state: str = "published",
) -> dict:
    res = client.post(
        "/api/sops",
        headers=admin_headers,
        json={
            "sop_code": sop_code,
            "title": title,
            "owner_department": "Operations",
        },
    )
    assert res.status_code == 201, res.text
    edit_res = client.put(
        f"/api/sops/{sop_code}",
        headers=admin_headers,
        json={
            "version_number": "1.0",
            "sections": [
                {"section_number": 2, "title": "Purpose", "content": purpose},
                {
                    "section_number": 7,
                    "title": "Procedure / Workflow",
                    "content": procedure,
                },
            ],
        },
    )
    assert edit_res.status_code == 200, edit_res.text
    ver = edit_res.json()
    if target_state == "draft":
        return ver

    assert (
        client.post(
            f"/api/sops/{sop_code}/review",
            headers=admin_headers,
            json={"target_status": "review", "comment": "Submit for review"},
        ).status_code
        == 200
    )
    if target_state == "review":
        return client.get(
            f"/api/sop-versions/{ver['id']}", headers=admin_headers
        ).json()

    assert (
        client.post(
            f"/api/sops/{sop_code}/approve",
            headers=admin_headers,
            json={"target_status": "approved", "comment": "Approve SOP"},
        ).status_code
        == 200
    )
    if target_state == "approved":
        return client.get(
            f"/api/sop-versions/{ver['id']}", headers=admin_headers
        ).json()

    pub_res = client.post(
        f"/api/sops/{sop_code}/publish",
        headers=admin_headers,
        json={"target_status": "published", "comment": "Publish SOP"},
    )
    assert pub_res.status_code == 200
    if target_state == "archived":
        arch_res = client.post(
            f"/api/sops/{sop_code}/archive",
            headers=admin_headers,
            json={"target_status": "archived", "comment": "Archive SOP"},
        )
        assert arch_res.status_code == 200
        return arch_res.json()
    return pub_res.json()


def test_section_aware_chunking_and_pdf_page_extraction(
    client: TestClient,
    role_headers: dict[RoleName, dict[str, str]],
    migrated_session_factory: sessionmaker[Session],
) -> None:
    admin_headers = role_headers[RoleName.ADMINISTRATOR]
    long_proc = (
        "Step 1: Verify synthetic intake fields carefully. " * 25
        + "\n\n"
        + "Step 2: Escalate urgent administrative concerns to designated coordinator. " * 25
    )
    pub = _create_sop_with_status(
        client,
        admin_headers,
        sop_code="MW-001",
        title="Incident Intake and Registration",
        purpose="Standardize intake documentation.",
        procedure=long_proc,
        target_state="published",
    )

    with migrated_session_factory() as session:
        detail = to_version_detail(get_sop_version_by_id(session, UUID(pub["id"])))
        chunks = chunk_published_sop_version(
            detail, max_chars=400, overlap_chars=60, page_map={2: 1, 7: 2}
        )
        assert len(chunks) >= 3
        sec2_chunks = [c for c in chunks if c.section_number == 2]
        sec7_chunks = [c for c in chunks if c.section_number == 7]
        assert len(sec2_chunks) == 1
        assert len(sec7_chunks) >= 2
        assert sec2_chunks[0].page_number == 1
        assert sec7_chunks[0].page_number == 2
        assert sec7_chunks[0].sop_code == "MW-001"
        assert sec7_chunks[0].version_number == "1.0"
        assert sec7_chunks[0].chunk_id.startswith("mw-001-v1.0-sec7-c")

        pdf_bytes = render_sop_version_pdf(detail)
        pages = extract_pdf_pages(pdf_bytes)
        assert len(pages) >= 1
        assert pages[0][0] == 1


def test_sentence_transformer_caching_faiss_persistence_and_restart_reload(
    client: TestClient,
    role_headers: dict[RoleName, dict[str, str]],
    migrated_session_factory: sessionmaker[Session],
    test_settings: Settings,
) -> None:
    admin_headers = role_headers[RoleName.ADMINISTRATOR]

    # Publish MW-003 (eligible), and create Draft/Review/Approved/Archived SOPs (must all be excluded!).
    pub_v1 = _create_sop_with_status(
        client,
        admin_headers,
        sop_code="MW-003",
        title="Crisis Escalation and Response Coordination",
        purpose="Coordinate urgent organizational response steps and human escalation.",
        procedure=(
            "Notify the on-duty crisis coordinator immediately when an acute distress "
            "or urgent welfare concern is flagged during intake."
        ),
        target_state="published",
    )
    _create_sop_with_status(
        client,
        admin_headers,
        sop_code="MW-010",
        title="Unpublished Draft Procedure",
        purpose="Draft crisis escalation secret rule.",
        procedure="Draft-only procedure that must never appear in FAISS retrieval.",
        target_state="draft",
    )
    _create_sop_with_status(
        client,
        admin_headers,
        sop_code="MW-011",
        title="In-Review Procedure",
        purpose="Review crisis escalation rule.",
        procedure="Review-only procedure that must never appear in FAISS retrieval.",
        target_state="review",
    )
    _create_sop_with_status(
        client,
        admin_headers,
        sop_code="MW-012",
        title="Approved Not Published Procedure",
        purpose="Approved but unpublished crisis escalation rule.",
        procedure="Approved-not-published procedure must never appear in FAISS retrieval.",
        target_state="approved",
    )
    _create_sop_with_status(
        client,
        admin_headers,
        sop_code="MW-013",
        title="Archived Procedure",
        purpose="Archived crisis escalation rule.",
        procedure="Archived procedure must never appear in FAISS retrieval.",
        target_state="archived",
    )

    # Verify SentenceTransformer model is cached once in-process.
    m1 = _load_sentence_transformer(test_settings.embedding_model)
    m2 = _load_sentence_transformer(test_settings.embedding_model)
    assert m1 is m2

    # Build real FAISS index via POST /api/rag/index as Administrator.
    idx_res = client.post("/api/rag/index", headers=admin_headers)
    assert idx_res.status_code == 200, idx_res.text
    job = idx_res.json()
    assert job["status"] == "completed"
    assert job["chunk_count"] == 2  # Only MW-003 sections 2 and 7!
    index_version = job["index_version"]

    # Verify integrity via /api/rag/verify.
    verify_res = client.get("/api/rag/verify", headers=admin_headers)
    assert verify_res.status_code == 200
    assert verify_res.json()["healthy"] is True
    assert verify_res.json()["faiss_vector_count"] == 2

    # Simulate fresh application restart: construct a brand-new storage/vector store/retriever
    # with zero shared in-memory state, reading persisted FAISS files + PostgreSQL/SQLite.
    with migrated_session_factory() as fresh_session:
        fresh_storage = LocalFilesystemIndexStorage(test_settings.faiss_index_path)
        fresh_embedder = SentenceTransformerEmbeddingProvider(test_settings.embedding_model)
        fresh_retriever = FAISSSOPRetriever(
            fresh_session,
            settings=test_settings,
            embedding_provider=fresh_embedder,
            storage=fresh_storage,
            similarity_threshold=0.25,
            trace_id="trace-restart-check",
        )
        passages, returned_ver = fresh_retriever.retrieve(
            "acute distress urgent welfare coordinator escalation",
            incident_category="distress_report",
        )
        assert returned_ver == index_version
        assert len(passages) >= 1
        assert all(p.reference.sop_id == "MW-003" for p in passages)
        assert passages[0].reference.version_number == "1.0"
        assert str(passages[0].reference.sop_version_id) == pub_v1["id"]
        assert passages[0].reference.relevance_score is not None

        # Verify RetrievedChunk historical trace was persisted.
        traces = list(
            fresh_session.scalars(
                select(RetrievedChunk).where(
                    RetrievedChunk.trace_id == "trace-restart-check"
                )
            ).all()
        )
        assert len(traces) >= 1
        assert traces[0].sop_code == "MW-003"
        assert traces[0].version_number == "1.0"

        # Threshold too high produces explicit empty result (no fabricated citations).
        strict_retriever = FAISSSOPRetriever(
            fresh_session,
            settings=test_settings,
            embedding_provider=fresh_embedder,
            storage=fresh_storage,
            similarity_threshold=0.999,
        )
        agent_out = SOPRetrievalAgent(
            DeterministicMockProvider(), retriever=strict_retriever
        ).run(
            SOPRetrievalAgentInput(
                query="unrelated quantum astrophysics query",
                incident_category="other",
            )
        )
        assert agent_out.no_relevant_source is True
        assert agent_out.passages == []
        assert agent_out.source_references == []


def test_version_supersession_preserves_historical_ref_and_excludes_old_version(
    client: TestClient,
    role_headers: dict[RoleName, dict[str, str]],
    migrated_session_factory: sessionmaker[Session],
    test_settings: Settings,
) -> None:
    admin_headers = role_headers[RoleName.ADMINISTRATOR]
    v1 = _create_sop_with_status(
        client,
        admin_headers,
        sop_code="MW-004",
        title="Professional Referral and Support Coordination",
        purpose="Coordinate external referral documentation.",
        procedure="Original v1.0 referral protocol with legacy intake checklist.",
        target_state="published",
    )

    with migrated_session_factory() as session:
        fast_embedder = DeterministicHashEmbeddingProvider()
        storage = LocalFilesystemIndexStorage(test_settings.faiss_index_path)
        job1 = ingest_published_sops(
            session, settings=test_settings, embedding_provider=fast_embedder, storage=storage
        )
        assert job1.status == "completed"

        ret1 = FAISSSOPRetriever(
            session,
            settings=test_settings,
            embedding_provider=fast_embedder,
            storage=storage,
            similarity_threshold=0.05,
            trace_id="trace-hist-v1",
        )
        p1, _ = ret1.retrieve(
            "referral protocol legacy intake checklist",
            incident_category="referral_request",
        )
        assert len(p1) >= 1
        assert p1[0].reference.version_number == "1.0"

    # Branch v2.0, approve, and publish (which supersedes v1.0 to archived).
    assert (
        client.put(
            "/api/sops/MW-004",
            headers=admin_headers,
            json={
                "version_number": "2.0",
                "sections": [
                    {
                        "section_number": 7,
                        "title": "Procedure / Workflow",
                        "content": "Updated v2.0 referral protocol with mandatory supervisor signoff.",
                    }
                ],
            },
        ).status_code
        == 200
    )
    assert (
        client.post(
            "/api/sops/MW-004/review",
            headers=admin_headers,
            json={"target_status": "review", "comment": "Review v2.0"},
        ).status_code
        == 200
    )
    assert (
        client.post(
            "/api/sops/MW-004/approve",
            headers=admin_headers,
            json={"target_status": "approved", "comment": "Approve v2.0"},
        ).status_code
        == 200
    )
    v2 = client.post(
        "/api/sops/MW-004/publish",
        headers=admin_headers,
        json={"target_status": "published", "comment": "Publish v2.0"},
    ).json()

    with migrated_session_factory() as session:
        fast_embedder = DeterministicHashEmbeddingProvider()
        storage = LocalFilesystemIndexStorage(test_settings.faiss_index_path)
        job2 = ingest_published_sops(
            session, settings=test_settings, embedding_provider=fast_embedder, storage=storage
        )
        assert job2.status == "completed"

        ret2 = FAISSSOPRetriever(
            session,
            settings=test_settings,
            embedding_provider=fast_embedder,
            storage=storage,
            similarity_threshold=0.05,
        )
        p2, _ = ret2.retrieve(
            "referral protocol supervisor signoff",
            incident_category="referral_request",
        )
        assert len(p2) >= 1
        assert all(p.reference.version_number == "2.0" for p in p2)
        assert all(str(p.reference.sop_version_id) == v2["id"] for p in p2)

        # Historical RetrievedChunk from trace-hist-v1 still points to v1.0!
        hist = session.scalar(
            select(RetrievedChunk).where(RetrievedChunk.trace_id == "trace-hist-v1")
        )
        assert hist is not None
        assert hist.version_number == "1.0"
        assert str(hist.sop_version_id) == v1["id"]

        # Superseded v1.0 is marked excluded_archived in DB.
        v1_row = session.get(SOPVersion, UUID(v1["id"]))
        assert v1_row is not None
        assert v1_row.rag_index_status == "excluded_archived"


def test_failed_indexing_and_corrupted_index_integrity_checks(
    client: TestClient,
    role_headers: dict[RoleName, dict[str, str]],
    migrated_session_factory: sessionmaker[Session],
    test_settings: Settings,
) -> None:
    admin_headers = role_headers[RoleName.ADMINISTRATOR]
    draft = _create_sop_with_status(
        client,
        admin_headers,
        sop_code="MW-005",
        title="Follow-up and Case Closure",
        purpose="Closure documentation steps.",
        procedure="Confirm follow-up before closure.",
        target_state="draft",
    )

    # Targeting an unpublished draft version via /api/rag/index fails visibly (422)
    # and records a failed job in /api/rag/errors.
    fail_res = client.post(
        "/api/rag/index",
        headers=admin_headers,
        json={"sop_version_id": draft["id"]},
    )
    assert fail_res.status_code == 422

    # Now publish MW-005 and simulate an unavailable embedding model during ingestion.
    assert (
        client.post(
            "/api/sops/MW-005/review",
            headers=admin_headers,
            json={"target_status": "review", "comment": "Submit"},
        ).status_code
        == 200
    )
    assert (
        client.post(
            "/api/sops/MW-005/approve",
            headers=admin_headers,
            json={"target_status": "approved", "comment": "Approve"},
        ).status_code
        == 200
    )
    pub = client.post(
        "/api/sops/MW-005/publish",
        headers=admin_headers,
        json={"target_status": "published", "comment": "Publish"},
    ).json()

    class _BrokenEmbedder:
        model_name = "broken-model"
        dimension = 384

        def embed_texts(self, _texts: list[str]):
            raise EmbeddingModelUnavailableError("Simulated offline model download error")

    with migrated_session_factory() as session:
        failed_job = ingest_published_sops(
            session,
            settings=test_settings,
            embedding_provider=_BrokenEmbedder(),
            target_version_id=UUID(pub["id"]),
        )
        assert failed_job.status == "failed"
        assert "Simulated offline model download error" in (failed_job.error_message or "")

        ver_row = session.get(SOPVersion, UUID(pub["id"]))
        assert ver_row is not None
        assert ver_row.rag_index_status == "failed"

    err_res = client.get("/api/rag/errors", headers=admin_headers)
    assert err_res.status_code == 200
    assert len(err_res.json()["failed_jobs"]) >= 2
    assert any(
        v["sop_code"] == "MW-005" for v in err_res.json()["failed_versions"]
    )

    # Rebuild succeeds using valid embedder, then corrupt FAISS bytes and verify integrity check catches it.
    rebuild_res = client.post("/api/rag/rebuild", headers=admin_headers)
    assert rebuild_res.status_code == 200
    idx_ver = rebuild_res.json()["index_version"]
    faiss_file = Path(test_settings.faiss_index_path) / idx_ver / "index.faiss"
    faiss_file.write_bytes(b"corrupted-faiss-bytes")

    verify_corrupt = client.get("/api/rag/verify", headers=admin_headers)
    assert verify_corrupt.status_code == 200
    assert verify_corrupt.json()["healthy"] is False
    assert any("checksum mismatch" in issue for issue in verify_corrupt.json()["issues"])


def test_rag_admin_only_rbac_and_end_to_end_pipeline_integration(
    client: TestClient,
    role_headers: dict[RoleName, dict[str, str]],
    migrated_session_factory: sessionmaker[Session],
) -> None:
    for role in (
        RoleName.INCIDENT_OPERATOR,
        RoleName.REVIEWER,
        RoleName.AUDITOR,
    ):
        headers = role_headers[role]
        assert client.get("/api/rag/status", headers=headers).status_code == 403
        assert client.post("/api/rag/index", headers=headers).status_code == 403
        assert client.post("/api/rag/rebuild", headers=headers).status_code == 403
        assert client.get("/api/rag/jobs", headers=headers).status_code == 403
        assert client.get("/api/rag/errors", headers=headers).status_code == 403
        assert client.get("/api/rag/verify", headers=headers).status_code == 403

    admin_headers = role_headers[RoleName.ADMINISTRATOR]
    _create_sop_with_status(
        client,
        admin_headers,
        sop_code="MW-001",
        title="Incident Intake and Registration",
        purpose="Guide staff on synthetic incident intake and escalation.",
        procedure=(
            "Log synthetic distress_report details, apply operational rubric, "
            "and route proposed action plan to authorized Reviewer."
        ),
        target_state="published",
    )
    assert client.post("/api/rag/index", headers=admin_headers).status_code == 200

    status_res = client.get("/api/rag/status", headers=admin_headers)
    assert status_res.status_code == 200
    assert status_res.json()["index_available"] is True
    assert status_res.json()["published_version_count"] == 1

    # Run full /api/agents/run-synthetic workflow in mock mode; SOPRetrievalAgent
    # automatically retrieves from FAISS and AuditAgent validates citations.
    run_res = client.post(
        "/api/agents/run-synthetic",
        headers=role_headers[RoleName.INCIDENT_OPERATOR],
        json={
            "title": "Synthetic Distress Report Coordination",
            "incident_category": "distress_report",
            "reported_at_text": "2026-12-13 14:00",
            "location_context": "Synthetic Office",
            "reporter_role": "Advisor",
            "synthetic_subject_alias": "SYNTH-RAG-001",
            "narrative_summary": (
                "Synthetic distress_report requiring intake registration and "
                "referral coordination through human review."
            ),
            "immediate_safety_concern_reported": True,
            "support_requested": "Coordinator callback",
            "is_synthetic": True,
        },
    )
    assert run_res.status_code == 200, run_res.text
    body = run_res.json()
    assert body["final_status"] == IncidentStatus.AWAITING_HUMAN_REVIEW.value
    assert body["retrieval_output"]["no_relevant_source"] is False
    assert body["retrieval_output"]["passages"][0]["reference"]["sop_id"] == "MW-001"
    assert body["audit_output"]["citations_verified"] is True
    assert body["audit_output"]["only_published_sops_used"] is True
    assert body["audit_output"]["human_review_verified"] is False


def test_publish_and_archive_auto_sync_rag(
    client: TestClient,
    role_headers: dict[RoleName, dict[str, str]],
    test_settings: Settings,
) -> None:
    test_settings.rag_auto_sync_on_publish = True
    admin_headers = role_headers[RoleName.ADMINISTRATOR]

    pub = _create_sop_with_status(
        client,
        admin_headers,
        sop_code="MW-006",
        title="Confidentiality and Information Management",
        purpose="Safeguard operational case records.",
        procedure="Restrict incident access to authorized organizational roles only.",
        target_state="published",
    )
    assert pub["rag_index_status"] == "indexed"

    status_after_pub = client.get("/api/rag/status", headers=admin_headers).json()
    assert status_after_pub["index_available"] is True
    assert status_after_pub["active_chunk_count"] == 2

    arch = client.post(
        "/api/sops/MW-006/archive",
        headers=admin_headers,
        json={"target_status": "archived", "comment": "Archive MW-006"},
    )
    assert arch.status_code == 200
    assert arch.json()["rag_index_status"] == "excluded_archived"

    status_after_arch = client.get("/api/rag/status", headers=admin_headers).json()
    assert status_after_arch["active_chunk_count"] == 0
