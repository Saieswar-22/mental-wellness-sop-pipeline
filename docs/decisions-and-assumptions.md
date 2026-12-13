# Decisions and Assumptions Register

This document records confirmed architectural decisions, open/configurable decisions that must not be guessed, and operational assumptions. Any future deviation from `docs/project-blueprint.md` must be recorded here.

## 1. Confirmed Decisions

| ID | Area | Decision | Rationale / Blueprint Reference |
| --- | --- | --- | --- |
| CD-001 | Scope | Non-clinical procedural support only; never diagnose, score clinical risk, or auto-execute | Blueprint Section 1.2 |
| CD-002 | Stack | Backend: Python 3.12 + FastAPI + SQLAlchemy + Pydantic + Alembic + PostgreSQL; Frontend: React + TypeScript + Tailwind CSS | Blueprint Section 3 |
| CD-003 | AI Providers | Dual provider abstraction: `DeterministicMockProvider` (mandatory offline default) and `GroqProvider` (`GROQ_API_KEY`, `GROQ_MODEL`) | Blueprint Section 7 |
| CD-004 | Agent Framework | Custom Python 5-agent orchestrator (Intake, Triage, SOP Retrieval, Response Planning, Audit); no MCP, LangChain, or LangGraph | Blueprint Sections 3, 6, 19.1 |
| CD-005 | RAG Pipeline | PyMuPDF extraction + section-aware chunking + Sentence Transformers embeddings + FAISS index + DB metadata | Blueprint Section 8 |
| CD-006 | RBAC Separation | SOP lifecycle management is strictly Administrator-only; incident response review (`review:decide`) is assigned to `Reviewer` to separate SOP governance from case review | Blueprint Section 4.2 |
| CD-007 | Test Data Policy | Synthetic data and fictional identities only; zero real personal/student/patient data | Blueprint Section 1.2, 13 |
| CD-008 | CLI | Typer CLI sharing the backend service layer | Blueprint Section 12 |
| CD-009 | Phase 0 Testing | Phase 0 schemas, workflow transitions, and RBAC permission matrices use `unittest`-compatible tests runnable with stdlib `unittest` as well as `pytest` once installed in Phase 1 | Keeps Phase 0 offline-verifiable without external installs |
| CD-010 | Password Hashing | Use `bcrypt` directly instead of `passlib[bcrypt]` in `backend/app/core/security.py` | Avoids `passlib` incompatibility with `bcrypt>=4.1` on Python 3.12 while maintaining standard bcrypt hashing |
| CD-011 | TestClient HTTPX | Include `httpx2>=2.0` in `backend[dev]` optional dependencies | Starlette 1.10+ deprecates `httpx` in `TestClient` in favor of `httpx2`; `httpx` remains in `api` for async/sync runtime HTTP calls |
| CD-012 | SOP PDF Export | Use `pymupdf` (`pymupdf.Story` + `DocumentWriter`) in `backend/app/services/sop_pdf_service.py` | Reuses blueprint-approved PyMuPDF dependency to generate multi-page A4 PDFs with running headers, page numbers (`Page X of Y`), 14 sections, references, and approval history |
| CD-013 | RAG Model & Store | Default to `sentence-transformers/all-MiniLM-L6-v2` (384-dim) + `faiss.IndexFlatIP` (`cosine_ip`) behind `IndexStorageBackend` (`FAISS_INDEX_PATH`) and `sop_chunks` DB table | Lightweight local-first model with offline-cached load (`local_files_only=True` fallback), zero Groq dependency for RAG, and durable rebuildability from PostgreSQL |

## 2. Open / Configurable Decisions (Do Not Guess)

| ID | Area | Current State | Impact / Required Action |
| --- | --- | --- | --- |
| OD-001 | Jurisdiction | **Not finalized** | Keep legal/regulatory references configurable. Confirm target jurisdiction before authoring jurisdiction-specific legal requirements (Blueprint Section 3.1, 14.3). |
| OD-002 | Organization Type | **Organization-independent** | Do not hard-code assumptions for a school, university, hospital, or employer; keep owner/department fields configurable (Blueprint Section 3.1, 5.4). |
| OD-003 | AWS Production Runtime & Storage | **Pending cost/compatibility check** | Frontend targets AWS Amplify Hosting; exact AWS service for FastAPI, managed PostgreSQL, and durable object storage for FAISS rebuilds will be chosen in Phase 10 after reviewing pricing and regional availability (Blueprint Section 3.1, 15.1). |
| OD-004 | Production Auth Provider | **Behind auth interface** | Phase 1 implements local JWT/hashed-password auth behind a clean auth service interface so an external IdP (e.g., Cognito/OIDC) can be swapped later without rewriting RBAC (Blueprint Section 3.1). |
| OD-005 | Repository License | **Pending owner confirmation** | `LICENSE` currently notes pending confirmation; confirm desired open-source or proprietary license before public release. |

## 3. Assumptions

- **AS-001:** Local development uses PostgreSQL (or Docker PostgreSQL) for database migrations and tests, with an isolated test database configuration.
- **AS-002:** Scanned/image-only PDFs requiring OCR are out of scope unless OCR is explicitly implemented and tested; PyMuPDF text extraction handles text-based PDFs and structured editor records remain authoritative.
- **AS-003:** Operational rubric rules in `TriageAgent` will be explicitly versioned (e.g., `rubric-v1`) and documented as non-clinical administrative urgency indicators requiring stakeholder review prior to real operational deployment.
