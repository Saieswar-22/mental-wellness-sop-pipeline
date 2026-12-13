# Mental Wellness Crisis Response SOP Pipeline

An AI-assisted procedural support application for authorized organizational staff. It helps staff record incident information, identify missing information and operational flags using a documented non-clinical rubric, retrieve relevant passages from approved and published Standard Operating Procedures (SOPs), generate proposed procedural response plans, and route proposals through mandatory human review.

> **Important Scope Notice:** This application is a workflow and documentation assistant. It is **not** a psychologist, therapist, diagnostic tool, clinical risk-scoring engine, treatment recommendation system, or autonomous emergency decision-maker.

## Key Principles

- **Human accountability first:** Mandatory human reviewer authorization before any proposed response can be finalized.
- **Controlled SOP knowledge:** Only Administrator-approved, published SOP versions are eligible for retrieval; published versions are immutable and historical incidents preserve exact version references.
- **Mock-first & offline-capable:** Includes a deterministic mock LLM provider requiring no API keys or internet access, alongside an optional Groq provider configured via environment variables.
- **Non-clinical & transparent:** Uses a versioned non-clinical operational rubric that makes missing information, uncertainty, and triggering facts explicit.
- **Synthetic data only:** All development, testing, and demonstration scenarios use synthetic records only.

## Repository Structure

```text
mental-wellness-crisis-response/
├── frontend/                   # React + TypeScript + Tailwind CSS web UI (Phase 7)
├── backend/                    # Python + FastAPI backend, agents, RAG, CLI
├── docs/                       # Blueprint, architecture, progress, handover, manuals
├── ai_interaction_log/         # Exported AI development transcripts & index
├── synthetic_data/             # Synthetic test scenarios and seed fixtures
├── scripts/                    # Utility and setup scripts
└── infrastructure/             # Container and deployment definitions (Phase 10)
```

## Documentation Index

- [Project Blueprint (Source of Truth)](docs/project-blueprint.md)
- [Implementation Progress](docs/IMPLEMENTATION_PROGRESS.md)
- [AI Handover Notes](docs/AI_HANDOVER.md)
- [Architecture Overview](docs/architecture.md)
- [Decisions and Assumptions Register](docs/decisions-and-assumptions.md)
- [Authoritative Source Register](docs/source-register.md)

## Current Status

- **Current Phase:** Phase 0 — Project setup and specification (Complete)
- **Next Phase:** Phase 1 — Backend foundation (FastAPI, PostgreSQL/SQLAlchemy, Alembic, Auth & RBAC)

See [docs/IMPLEMENTATION_PROGRESS.md](docs/IMPLEMENTATION_PROGRESS.md) and [docs/AI_HANDOVER.md](docs/AI_HANDOVER.md) for current details.
