# Mental Wellness Crisis Response SOP Pipeline

## Project Brief, Architecture, and Implementation Guide

**Document version:** 1.0  
**Status:** Implementation blueprint  
**Primary deployment target:** AWS Amplify for the frontend, with separately hosted backend services  
**Fallback deployment:** Vercel + Render + Neon  
**Development approach:** Local-first, mock-provider-first, deployment-ready  
**Intended implementation environment:** Antigravity  

---

## 1. Project Overview

The **Mental Wellness Crisis Response SOP Pipeline** is an AI-assisted procedural support application for authorized organizational staff. It helps staff record incident information, identify missing information and operational flags using a documented non-clinical rubric, retrieve relevant approved Standard Operating Procedure (SOP) passages, prepare a proposed procedural response, and route that proposal through human review.

The application is a workflow and documentation assistant. It is **not** a psychologist, therapist, diagnostic tool, treatment recommendation system, or autonomous emergency decision-maker.

### 1.1 Core objectives

- Provide a structured workspace for incident registration and case tracking.
- Use a coordinated set of specialized AI agents to assist with procedural tasks.
- Apply a transparent, documented, non-clinical operational rubric.
- Retrieve relevant passages only from approved and published SOP versions.
- Generate proposed actions grounded in retrieved SOP material.
- Require authorized human review before a proposed response is finalized.
- Maintain traceable records of inputs, agent activity, SOP versions, decisions, and changes.
- Provide reports and audit history.
- Work without paid AI credentials through a deterministic mock provider.
- Provide a polished, responsive, accessible web application and a supporting CLI.

### 1.2 Explicit boundaries

The system must never:
- Diagnose a mental health condition.
- Provide clinical treatment or therapy.
- Claim that an AI-generated result determines whether a person is safe or unsafe.
- Replace emergency services, qualified professionals, or organizational response policies.
- Autonomously approve or execute a response plan.
- Hide uncertainty or missing information.
- Use real personal, student, patient, or sensitive incident data during development or demonstrations.

Use synthetic scenarios and fictional identities for testing, screenshots, demos, and documentation.

---

## 2. Requirements and Assignment Deliverables

The implementation must provide:

1. A complete runnable source-code repository.
2. A web application with role-based access control.
3. A Python backend and agent orchestration pipeline.
4. A deterministic mock LLM provider that requires no API key or internet access.
5. An optional Groq-powered LLM provider.
6. SOP creation, controlled review, approval, publishing, versioning, and archiving.
7. Retrieval-augmented generation (RAG) over approved SOP content.
8. A command-line interface (CLI).
9. Automated tests and synthetic test scenarios.
10. An operator manual.
11. A developer/technical manual.
12. Documentation of design decisions and assumptions.
13. AI interaction transcripts in `ai_interaction_log/`.
14. Shareable AI conversation links where the platform provides them.
15. Authoritative references for any legal, regulatory, or operational claims.

Do not fabricate AI transcripts or share links. Export the actual conversations used during development and record their dates, tools, and purpose.

---

## 3. Confirmed Design Decisions

| Area | Decision |
| --- | --- |
| Application type | Full-stack web application |
| Main interface | Modern, polished enterprise-style web UI |
| Frontend | React + TypeScript + Tailwind CSS |
| Backend | Python + FastAPI |
| Database | PostgreSQL |
| ORM and validation | SQLAlchemy + Pydantic |
| LLM provider | Groq API, configurable through environment variables |
| Offline/demo provider | Deterministic Python mock provider |
| Agent framework | Custom Python agents and orchestrator |
| MCP | Not required; do not introduce MCP |
| RAG | Custom Python retrieval pipeline |
| Embeddings | Sentence Transformers |
| Vector index | FAISS |
| PDF extraction | PyMuPDF |
| SOP authoring | Structured web editor |
| SOP export | PDF export |
| CLI | Typer |
| Testing | Pytest; frontend tests with an appropriate React testing tool |
| Language | English for initial release |
| Primary deployment | AWS Amplify for frontend; separate AWS hosting for FastAPI |
| Fallback deployment | Vercel + Render + Neon |
| Development | Local-first |
| Test data | Synthetic data only |

### 3.1 Decisions intentionally left configurable

Do not silently invent answers to these items:

- **Jurisdiction:** Not yet finalized. Keep jurisdiction-specific legal and regulatory references configurable. Confirm the jurisdiction before writing jurisdiction-specific legal requirements.
- **Organization type:** Keep the system organization-independent. Do not assume a college, school, hospital, or other specific organization.
- **Production hosting details:** Select the exact AWS service for FastAPI, database, and file/object storage only after checking current pricing, regional availability, and deployment requirements.
- **Production authentication provider:** Keep authentication behind a clear interface so the provider can be selected without rewriting application authorization logic.

Where a decision is not finalized, document it as an open decision rather than guessing.

---

## 4. User Roles and Permissions

SOP management is **Administrator-only**. This restriction must be enforced by the backend API, not merely by hiding navigation links.

### 4.1 Roles

#### Administrator

- Manage users and role assignments.
- Create and edit SOP drafts.
- Submit SOPs into the administrative review process.
- Approve and publish SOP versions.
- Archive SOPs.
- Manage SOP references and document metadata.
- Trigger or monitor RAG indexing.
- Export SOPs to PDF.
- Configure system and provider settings.
- View system-level audit information.

#### Incident Operator

- Register incidents using synthetic or authorized operational data.
- View incidents permitted by their access scope.
- Run the AI-assisted workflow.
- View operational flags, missing information, retrieved approved SOP passages, and proposed response plans.
- Submit cases for human review.
- Cannot create, edit, approve, publish, or archive SOPs.

#### Reviewer

- Review proposed incident response plans.
- Approve, reject, or request revision of a proposed response.
- Record a rationale and review notes.
- Cannot approve or publish SOP documents.

#### Auditor

- Read authorized historical records, reports, and audit trails.
- Cannot change incident or SOP records.

### 4.2 Authorization requirements

- Enforce permissions on every protected backend endpoint.
- Apply least-privilege access.
- Record sensitive administrative and workflow actions in the audit trail.
- Do not rely on frontend-only role checks.
- Test both permitted and forbidden operations for every role.
- Keep SOP lifecycle permissions separate from incident response review permissions.

---

## 5. SOP Knowledge Management

### 5.1 Proposed SOP collection

These are proposed document identifiers and topics. Their final contents must be researched, reviewed, and approved before publication.

| ID | Proposed title |
| --- | --- |
| MW-001 | Incident Intake and Registration |
| MW-002 | Initial Concern Assessment |
| MW-003 | Crisis Escalation and Response Coordination |
| MW-004 | Professional Referral and Support Coordination |
| MW-005 | Follow-up and Case Closure |
| MW-006 | Confidentiality and Information Management |
| MW-007 | Missing Information and Exception Handling |
| MW-008 | AI Governance and Human Oversight |

The wording and scope of each SOP must remain procedural and non-clinical. Avoid inventing clinical thresholds or presenting a generic rubric as a validated clinical instrument.

### 5.2 Standard SOP document structure

Use a controlled-document format with these sections:

1. Document Control
2. Purpose
3. Scope
4. Definitions and Abbreviations
5. Roles and Responsibilities
6. Preconditions and Required Resources
7. Procedure / Workflow
8. Decision Points and Escalation
9. Documentation and Records
10. Exceptions and Special Cases
11. References
12. Related Documents
13. Revision History
14. Approval and Authorization

This is a project-selected structure informed by documented-information control principles. Do not claim that ISO 9001 prescribes this exact SOP template or that this application is ISO-certified.

### 5.3 SOP lifecycle

**Draft -> Review -> Approved -> Published -> Archived**

Rules:
- SOP management is Administrator-only.
- Published versions are immutable.
- Editing a published SOP creates a new draft version.
- Store the identity and timestamp of each lifecycle action.
- Store reviewer/approver comments and decisions.
- New incident workflows use only currently published SOP versions.
- Historical incidents retain references to the exact SOP versions and chunks used at processing time.
- Archiving prevents an SOP from being selected for new workflows while preserving historical references.
- Publishing triggers RAG indexing or synchronization.
- Failed indexing must be visible and must not silently mark the new version as available to retrieval.
- The RAG index must be reproducible from authoritative published SOP content.

### 5.4 SOP editor

Build a structured editor rather than a plain unstructured text box.

The editor should support:
- SOP identifier and title.
- Version number.
- Owner/department field, configurable for the organization.
- Effective date and review date.
- Status.
- Structured section editing.
- Reference records with title, publisher, publication date, URL, and exact page/section/provision.
- Revision history.
- Draft save and validation.
- Review and approval actions.
- Publish and archive actions.
- PDF export.
- RAG indexing status.

---

## 6. AI Agent Architecture

Implement five specialized agents behind a common provider interface. A Python orchestrator controls the workflow and persists each stage.

### 6.1 Intake Agent

Responsibilities:
- Validate the submitted incident form.
- Normalize and structure the provided information.
- Identify missing or contradictory fields.
- Ask for clarification through the application workflow when appropriate.
- Produce a structured intake result.

Must not infer facts that were not supplied.

### 6.2 Triage Agent & Non-Clinical Concern Assessment

Responsibilities:
- Apply the project's documented, non-clinical operational rubric (`rubric-v1`) and hybrid concern assessment (`concern-assessment-v1`).
- Classify each submitted record into one of four **operational support-routing levels** (strictly non-clinical):
  - `LEVEL 1 — IMMEDIATE HUMAN ATTENTION`: Supplied record contains explicit escalation triggers under approved policy (never delayed behind the ordinary review queue; cannot be downgraded by an LLM).
  - `LEVEL 2 — PROMPT HUMAN FOLLOW-UP`: Supplied record indicates elevated operational concern or time-sensitive/daily-functioning disruption requiring prompt outreach.
  - `LEVEL 3 — ROUTINE SUPPORT COORDINATION`: No immediate escalation indicator identified and supplied fields are complete; routine human coordination and follow-up are recommended *(never indicates safety clearance or that human support is unnecessary)*.
  - `LEVEL 4 — INSUFFICIENT INFORMATION`: Supplied fields are incomplete or contradictory, preventing reliable operational routing until clarified.
- Extract operational indicators strictly from supplied facts, list information gaps/contradictions, attach published SOP citations (via retrieval integration), explain uncertainty, and enforce `requires_human_review=True`.

Distinction between Operational Routing and Clinical Assessment:
- **Operational routing** determines procedural priority, human outreach timing, missing-information requests, and relevant published SOP guidance using supplied intake facts and approved institutional rules.
- **Clinical assessment** involves clinical diagnosis, symptom evaluation, validated psychiatric risk scoring, or treatment planning — **strictly prohibited** in this pipeline.

Restrictions:
- No diagnosis.
- No clinical risk score.
- No claim that a person is safe or unsafe.
- No replacement of professional or emergency judgment.
- The rubric and assessment rules must remain transparent, versioned, deterministically guardrailed against LLM downgrades or fabricated evidence, and reviewed by appropriate organizational stakeholders before operational use.

### 6.3 SOP Retrieval Agent

Responsibilities:
- Search only approved, published SOP content.
- Retrieve relevant passages using the RAG pipeline.
- Return SOP identifier, title, version, section, page or location where available, and chunk reference.
- Return a clear no-result state when no sufficiently relevant approved content is found.

Do not invent SOP citations or use draft/archived SOP content for active response generation.

### 6.4 Response Planning Agent

Responsibilities:
- Prepare a proposed procedural action plan.
- Ground each recommended procedural step in retrieved SOP passages.
- Distinguish source-backed steps from information gaps.
- State assumptions and uncertainty.
- Route the proposal for human review.

The agent must not execute the plan or present it as a final authorized decision.

### 6.5 Audit Agent

Responsibilities:
- Check workflow completeness.
- Check that cited SOP versions were published and available to the workflow.
- Check that required human review has occurred before finalization.
- Record agent inputs/outputs and relevant metadata.
- Generate a structured audit summary and report.

### 6.6 Orchestrator

The orchestrator:
- Controls execution order.
- Applies retry and failure policies.
- Stores intermediate outputs.
- Prevents unauthorized transitions.
- Requires human approval at the defined gate.
- Records provider/model/configuration metadata.
- Ensures the same workflow can run using either Groq or the deterministic mock provider.

### 6.7 Common agent output format

Use validated structured schemas, for example:

```json
{
  "agent_name": "intake",
  "status": "completed",
  "summary": "Structured intake summary",
  "findings": [],
  "missing_information": [],
  "warnings": [],
  "source_references": [],
  "requires_human_review": false,
  "provider": "mock",
  "model": "deterministic-v1"
}
```

Define a separate Pydantic model for each agent output. Do not depend on free-form prose as the only machine-readable result.

---

## 7. AI Provider Design

### 7.1 Provider interface

Create a shared provider interface, such as:

```python
class LLMProvider:
    def generate(self, prompt: str, *, response_schema: dict | None = None):
        raise NotImplementedError
```

Implement:
- `GroqProvider`
- `DeterministicMockProvider`

The exact method signature can be improved during implementation, but both providers must satisfy the same contract.

### 7.2 Groq provider

- Read the API key from an environment variable such as `GROQ_API_KEY`.
- Keep the model name configurable through `GROQ_MODEL`.
- Never hard-code API keys.
- Handle timeouts, rate limits, invalid responses, and provider errors.
- Validate structured responses before storing them.
- Record provider and model metadata.
- Do not send real personal or sensitive data to an external provider during development or testing.

### 7.3 Deterministic mock provider

The mock provider is mandatory.

Requirements:
- Requires no API key.
- Works without internet.
- Produces repeatable outputs for the same input.
- Uses the same agent and orchestration interfaces as Groq mode.
- Supports predictable scenarios for tests and demonstrations.
- Clearly labels outputs as simulated/mock.
- Must not pretend that a simulated result came from a real LLM.
- Must support the complete application workflow, including human review and audit.

The application must be fully demonstrable in mock mode.

---

## 8. Retrieval-Augmented Generation (RAG)

### 8.1 Ingestion pipeline

1. Select an approved and published SOP version.
2. Extract text from the authoritative structured SOP record or imported PDF.
3. Preserve section headings and page/location metadata.
4. Clean and normalize extracted text without losing source structure.
5. Split content into chunks using section-aware chunking.
6. Generate embeddings using Sentence Transformers.
7. Store vectors in FAISS.
8. Store chunk metadata and source text in the database or a controlled persistence layer.
9. Record index version, document version, and ingestion timestamp.
10. Make the indexed version available only after successful validation.

### 8.2 Retrieval pipeline

1. Receive a workflow query.
2. Apply appropriate metadata filters.
3. Retrieve relevant chunks from the FAISS index.
4. Optionally rerank results if justified by evaluation.
5. Return source metadata with each passage.
6. Pass retrieved passages to the Response Planning Agent.
7. Validate that generated citations refer to supplied retrieved passages.

### 8.3 Important RAG rules

- Only published SOP versions are eligible for new workflows.
- Draft and archived versions must not appear in active retrieval.
- Historical incident records must retain their original source/version references.
- Never fabricate page numbers, sections, quotations, or citations.
- Display a no-relevant-source result when retrieval is insufficient.
- Store the source text and metadata required to reconstruct the index.
- Make the index rebuildable; do not rely on an ephemeral server filesystem.
- Evaluate retrieval quality using a curated synthetic query set.

### 8.4 PDF handling

Use PyMuPDF for PDF text extraction. Preserve page numbers and document metadata. Handle scanned PDFs as a separate capability; do not claim OCR support unless OCR is actually implemented and tested. The structured SOP editor should remain the authoritative source for SOPs authored inside the application.

---

## 9. Application Workflow

### 9.1 Main incident workflow

1. Incident Operator opens the Incident Operations Workspace.
2. Operator creates a record through the guided intake wizard.
3. Backend validates the submitted fields.
4. Intake Agent structures the information and identifies missing fields.
5. Triage Agent applies the approved non-clinical operational rubric.
6. SOP Retrieval Agent retrieves relevant published SOP passages.
7. Response Planning Agent prepares a proposed procedural plan.
8. Audit Agent checks source references and workflow completeness.
9. Application presents the proposed plan and supporting evidence.
10. Reviewer examines the proposal and records a decision.
11. If changes are requested, the case returns to the appropriate workflow stage.
12. Only after the required human authorization can the response be marked finalized.
13. The application records the full activity history and produces reports.

### 9.2 Human review gate

Human review is mandatory before a proposed response is finalized.

The review interface should show:
- Submitted incident information.
- Missing information and uncertainty.
- Operational flags and their explanations.
- Agent outputs.
- Retrieved SOP passages and version identifiers.
- Proposed procedural steps.
- Source coverage and unsupported items.
- Reviewer decision and rationale.

Reviewer actions:
- Approve proposal.
- Reject proposal.
- Request revision.
- Add review notes.

Do not allow the AI to approve its own output.

### 9.3 Workflow statuses

Use explicit, documented statuses, for example:

- Draft
- Submitted
- Processing
- Needs Information
- Awaiting Human Review
- Revision Requested
- Approved by Reviewer
- Rejected by Reviewer
- Finalized
- Closed
- Processing Failed

Define allowed transitions centrally in the backend. Do not let the frontend freely set arbitrary statuses.

---

## 10. Frontend UX and Screens

The UI should look like a polished, modern enterprise SaaS product: clear hierarchy, accessible contrast, responsive layouts, useful empty states, restrained colors, consistent spacing, and clear loading/error states.

### 10.1 Main navigation

**Workspace**
- Dashboard
- Incident Management
- Human Review
- Agent Execution

**Knowledge**
- SOP Management (Administrator only)

**Reporting**
- Reports
- Audit Trail

**Administration**
- User Management
- Roles and Permissions
- System Settings
- LLM / Mock Configuration

Hide restricted navigation items from unauthorized roles, while also enforcing authorization in the backend.

### 10.2 Dashboard

Show relevant operational summaries, such as:
- Total incidents in the permitted scope.
- Cases awaiting review.
- Cases needing additional information.
- Recently updated cases.
- Workflow processing status.
- Recent administrative activity where authorized.

Do not show misleading clinical risk scores or unsupported analytics.

### 10.3 Incident Operations Workspace

Main page:
- Search and filters.
- New Incident button.
- Status summary metrics.
- Sortable, paginated incident table.
- Clear status labels and timestamps.

Incident creation wizard:
1. Incident Information
2. Additional Context
3. Validation and Review
4. Submit for Processing

Incident detail tabs:
- Overview
- AI Processing
- SOP References
- Proposed Response
- Human Review
- Activity Timeline
- Reports

### 10.4 Agent Execution view

Show:
- Agent name and purpose.
- Execution state.
- Start/end timestamps.
- Provider and model.
- Validated output summary.
- Warnings and errors.
- Retrieved source references.

Do not expose secrets, hidden reasoning, or private chain-of-thought. Show concise explanations, evidence, and validated results instead.

### 10.5 Administrator-only SOP Management

Include:
- SOP Library dashboard.
- Create SOP.
- Structured SOP editor.
- Reference manager.
- Draft/review/approval/publish workflow.
- Version history.
- Archive action.
- PDF export.
- RAG synchronization status and logs.

### 10.6 Human Review

Include:
- Queue of proposals awaiting review.
- Case and source context.
- Proposed steps and supporting SOP passages.
- Missing information and uncertainty.
- Approve, reject, and request-revision actions.
- Mandatory rationale/comment where appropriate.

### 10.7 Reports and Audit Trail

Reports should be based on persisted, authorized data. Provide filters, date ranges, export options, and clear definitions for metrics.

Audit events should include:
- Actor and role.
- Action.
- Entity and identifier.
- Timestamp.
- Relevant before/after state or change summary.
- Workflow/trace identifier.
- Provider/model metadata when relevant.

Avoid storing unnecessary sensitive text in logs.

---

## 11. Backend Architecture

Suggested backend structure:

```text
backend/
├── app/
│   ├── main.py
│   ├── api/
│   │   ├── routes/
│   │   └── dependencies/
│   ├── core/
│   │   ├── config.py
│   │   ├── security.py
│   │   ├── permissions.py
│   │   └── logging.py
│   ├── db/
│   │   ├── session.py
│   │   ├── models/
│   │   └── repositories/
│   ├── schemas/
│   ├── services/
│   ├── agents/
│   │   ├── base.py
│   │   ├── intake_agent.py
│   │   ├── triage_agent.py
│   │   ├── sop_retrieval_agent.py
│   │   ├── response_planning_agent.py
│   │   └── audit_agent.py
│   ├── orchestration/
│   ├── providers/
│   │   ├── base.py
│   │   ├── groq_provider.py
│   │   └── mock_provider.py
│   ├── rag/
│   │   ├── ingestion.py
│   │   ├── chunking.py
│   │   ├── embeddings.py
│   │   ├── vector_store.py
│   │   └── retrieval.py
│   ├── workflows/
│   ├── audit/
│   └── cli/
├── tests/
├── alembic/
├── pyproject.toml
└── .env.example
```

Adapt the exact layout if implementation reveals a better separation, but preserve clear boundaries between API, business logic, agents, providers, RAG, persistence, and authorization.

### 11.1 Suggested API groups

- `/api/auth`
- `/api/users`
- `/api/incidents`
- `/api/workflows`
- `/api/agents`
- `/api/reviews`
- `/api/sops`
- `/api/sop-versions`
- `/api/sop-references`
- `/api/rag`
- `/api/reports`
- `/api/audit`
- `/api/settings`

Protect endpoints using role and resource-level authorization. SOP write/lifecycle endpoints must be Administrator-only.

### 11.2 Suggested database entities

Design and normalize the database around entities such as:

- User
- Role
- Permission
- Incident
- IncidentAttachment (only if needed and safely controlled)
- IncidentWorkflow
- AgentExecution
- AgentOutput
- SOP
- SOPVersion
- SOPSection
- SOPReference
- SOPApproval
- SOPIndexJob
- RetrievedChunk
- ProposedResponse
- HumanReview
- AuditEvent
- SystemSetting

Use UUIDs or another consistent identifier strategy. Add timestamps, ownership, status, and version fields where appropriate. Use migrations rather than manually changing production schemas.

---

## 12. CLI Requirements

The CLI supplements the web application and satisfies operational/developer workflows.

Use Typer. Suggested commands:

```text
app db upgrade
app users create-admin
app sops validate
app sops ingest
app sops reindex
app workflow run --provider mock --scenario <scenario-name>
app reports export
app system check
```

The exact syntax can be refined. CLI commands must use the same service layer as the API where practical. Protect administrative operations and document their intended operator.

---

## 13. Security, Privacy, and Governance

Implement security as a core requirement, not a final cosmetic step.

- Use synthetic data for all development and demonstrations.
- Do not commit `.env` files, API keys, database passwords, or tokens.
- Provide `.env.example` with placeholder values only.
- Hash passwords using a suitable password-hashing algorithm if local password authentication is implemented.
- Use secure session/token handling.
- Enforce server-side authorization.
- Validate and sanitize inputs.
- Apply request size and rate limits where appropriate.
- Use HTTPS in deployed environments.
- Protect secrets using the deployment platform's secret manager.
- Avoid placing sensitive incident text in application logs.
- Define retention and deletion rules before production use.
- Keep audit records protected from unauthorized modification.
- Record AI provider, model, prompt/template version, and execution metadata as appropriate.
- Make it clear to users when they are viewing simulated mock output.
- Do not send real sensitive information to Groq or any external service unless an organization has explicitly approved that processing and its privacy/security requirements.

This project blueprint is not legal advice or a claim of regulatory compliance. Legal and regulatory requirements must be researched for the confirmed jurisdiction and organization.

---

## 14. Authoritative References and Source Handling

Use authoritative sources for operational, legal, and regulatory claims. Record:
- Exact document title.
- Issuing organization/publisher.
- Publication or effective date.
- Version.
- Exact page, section, paragraph, or provision.
- Official URL.
- Date accessed.
- Which SOP or design decision uses the source.

### 14.1 Initial operational reference

**World Health Organization, War Trauma Foundation, and World Vision International --- *Psychological First Aid: Guide for Field Workers* (2011).**

Official publication page:  
https://www.who.int/publications/i/item/9789241548205

Use this as a relevant operational guidance source where appropriate. It is not a complete organizational crisis-response policy, universal law, or a substitute for qualified professional judgment. Verify the exact pages/sections before citing it in an SOP.

### 14.2 Document control reference

The project may use the documented-information principles of ISO 9001:2015 Clause 7.5 as a design reference for document control. Do not claim that ISO 9001 specifies this exact SOP structure or that the project is certified or compliant merely because these principles are used.

### 14.3 Jurisdiction-specific research

Do not write jurisdiction-specific legal requirements until the jurisdiction has been confirmed. Avoid unsupported statements such as "the law requires" unless the exact current authoritative provision has been verified.

---

## 15. Deployment Strategy

### 15.1 Primary: AWS Amplify-based deployment

AWS Amplify is the preferred first deployment attempt, primarily for frontend hosting.

Expected separation:

- **Frontend:** AWS Amplify Hosting for the React application.
- **Backend:** A separate AWS service capable of hosting Python FastAPI.
- **Database:** A managed PostgreSQL option selected after cost and compatibility review.
- **Object storage:** Persistent object storage for files and backups if required.
- **Secrets:** Managed secrets/environment configuration.
- **Logs/monitoring:** Appropriate AWS logging and monitoring services.
- **LLM:** Groq API, called from the backend only.

Important:
- Do not assume Amplify Hosting directly runs the Python FastAPI service.
- Select the backend runtime separately.
- Verify persistent storage for FAISS indexes and uploaded documents.
- Prefer a rebuildable index stored in durable storage rather than relying on an ephemeral container filesystem.
- Review current AWS pricing, regional availability, and free-tier eligibility before deployment.
- Configure budgets and billing alerts before enabling paid resources.
- Do not claim that the entire AWS architecture is free.

### 15.2 Fallback: Vercel + Render + Neon

If the AWS route is impractical because of cost, complexity, or compatibility:

- **Frontend:** Vercel.
- **Backend:** Render.
- **Database:** Neon PostgreSQL.
- **LLM:** Groq API.
- **Persistent files/index:** Select a durable storage strategy compatible with the chosen services.

Before switching:
- Confirm the backend can access the database securely.
- Confirm migrations run correctly.
- Confirm uploaded files and indexes survive redeployments/restarts.
- Check free-tier limitations, service sleep behavior, storage limits, and current pricing.
- Keep environment configuration separate from application code.

### 15.3 Deployment-independent design

Build the application so deployment providers can be changed without rewriting business logic:
- Use environment-driven configuration.
- Keep database access behind repositories/services.
- Keep file/object storage behind a storage interface.
- Keep LLM providers behind the provider interface.
- Keep FAISS persistence and rebuild operations explicit.
- Containerize the FastAPI backend.
- Maintain separate local, test, and production configurations.

### 15.4 Deployment order

1. Complete local development.
2. Run all backend and frontend tests.
3. Validate mock mode end-to-end.
4. Validate Groq mode with a test key, if available.
5. Containerize and document the backend.
6. Deploy frontend and backend to AWS.
7. Test authentication, API calls, database persistence, RAG retrieval, and audit logging.
8. Review costs and operational limitations.
9. If AWS is not practical, deploy the same code using Vercel + Render + Neon.

---

## 16. Testing and Quality Assurance

### 16.1 Backend tests

- Unit tests for each agent.
- Unit tests for both providers.
- Orchestrator sequencing and failure handling.
- Pydantic schema validation.
- Role and permission tests.
- SOP lifecycle transition tests.
- RAG ingestion and retrieval tests.
- Citation/source-version validation.
- Human review gate tests.
- Audit event tests.
- API integration tests.
- Database migration tests.

### 16.2 Frontend tests

- Component tests.
- Form validation tests.
- Role-based navigation tests.
- Incident wizard tests.
- Human review interaction tests.
- SOP editor permission tests.
- Loading, error, empty, and success states.
- Responsive layout and accessibility checks.

### 16.3 End-to-end scenarios

Create synthetic scenarios that test:
- Complete intake with sufficient information.
- Missing information.
- Contradictory information.
- No sufficiently relevant SOP result.
- RAG index unavailable.
- Groq provider unavailable.
- Mock provider execution.
- Agent failure and retry behavior.
- Reviewer requests revision.
- Reviewer rejects a proposal.
- Reviewer approves a proposal.
- Unauthorized user attempts SOP modification.
- New SOP version published while historical incidents retain their old version reference.

### 16.4 Acceptance criteria

The project is not ready for demonstration until:
- A fresh developer can run it using documented steps.
- Mock mode works without credentials or internet access.
- The main incident workflow completes in mock mode.
- Human review is mandatory before finalization.
- Non-admin users cannot modify SOPs through either UI or API.
- RAG returns traceable published SOP references.
- Historical incidents retain the exact SOP version used.
- Audit events are persisted.
- Tests pass.
- No real personal or sensitive data is present in the demo dataset.
- Documentation explains known limitations.

---

## 17. Repository Structure

Suggested top-level layout:

```text
mental-wellness-crisis-response/
├── frontend/
├── backend/
├── docs/
│   ├── project-blueprint.md
│   ├── operator-manual.md
│   ├── developer-manual.md
│   ├── architecture.md
│   ├── data-dictionary.md
│   ├── api-guide.md
│   ├── security-and-privacy.md
│   ├── source-register.md
│   └── decisions-and-assumptions.md
├── ai_interaction_log/
│   ├── README.md
│   └── exports/
├── synthetic_data/
│   ├── scenarios/
│   └── seed/
├── scripts/
├── infrastructure/
├── .gitignore
├── README.md
└── LICENSE
```

Do not add real incident records to `synthetic_data/`. Keep secrets and local databases out of version control.

---

## 18. Implementation Roadmap

Implement in phases. Keep each phase runnable and testable before moving to the next.

### Phase 0 --- Project setup and specification

- Create repository and folder structure.
- Write the project README and architecture documentation.
- Create decision/assumption register.
- Confirm jurisdiction before legal research.
- Define Pydantic schemas and workflow statuses.
- Define role/permission matrix.

**Exit criteria:** The project structure, decisions, schemas, and workflow are documented.

### Phase 1 --- Backend foundation

- Set up FastAPI.
- Configure settings and environment variables.
- Configure PostgreSQL and SQLAlchemy.
- Add Alembic migrations.
- Implement authentication and role-based authorization.
- Add health-check endpoint.
- Add structured logging.

**Exit criteria:** Backend starts locally, database migrations work, and protected endpoints enforce roles.

### Phase 2 --- Provider abstraction and mock mode

- Define provider interface.
- Implement deterministic mock provider.
- Add Groq provider.
- Add provider selection via configuration.
- Validate and normalize provider output.

**Exit criteria:** Same test workflow can run using mock or Groq configuration.

### Phase 3 --- Agent pipeline

- Implement Intake Agent.
- Implement Triage Agent and versioned non-clinical rubric.
- Implement SOP Retrieval Agent interface.
- Implement Response Planning Agent.
- Implement Audit Agent.
- Implement orchestrator and persisted agent execution records.

**Exit criteria:** A synthetic scenario runs through the pipeline in mock mode with structured outputs.

### Phase 4 --- SOP management

- Implement SOP and SOP version data models.
- Implement administrator-only structured editor APIs.
- Implement lifecycle and immutable published versions.
- Implement reference management.
- Implement PDF export.
- Add lifecycle audit events.

**Exit criteria:** Only administrators can manage SOPs; published versions are immutable and traceable.

### Phase 5 --- RAG

- Implement SOP ingestion and extraction.
- Implement section-aware chunking.
- Implement Sentence Transformers embeddings.
- Implement FAISS index.
- Implement metadata filtering and retrieval.
- Implement source/version citation validation.
- Implement index rebuild and persistence strategy.

**Exit criteria:** Retrieval returns only eligible published content with accurate source metadata.

### Phase 6 --- Incident workflow and human review

- Implement incident intake APIs.
- Implement workflow state transitions.
- Connect agents and RAG.
- Implement proposal persistence.
- Implement reviewer queue and decisions.
- Enforce human approval gate.
- Implement activity timeline and audit records.

**Exit criteria:** Full synthetic incident workflow completes, including human review and finalization.

### Phase 7 --- Frontend

- Set up React, TypeScript, and Tailwind.
- Build application shell and navigation.
- Build dashboard.
- Build Incident Operations Workspace.
- Build guided incident wizard.
- Build incident detail tabs.
- Build Agent Execution view.
- Build Human Review workspace.
- Build administrator-only SOP Management.
- Build Reports and Audit Trail.
- Add responsive and accessible states.

**Exit criteria:** All core workflows can be completed through the web interface.

### Phase 8 --- CLI, reporting, and documentation

- Implement Typer CLI.
- Implement reports and exports.
- Write operator manual.
- Write developer manual.
- Write API and architecture documentation.
- Write source register and decision log.
- Export actual AI interaction transcripts.

**Exit criteria:** A reviewer can understand, run, test, and operate the application using the documentation.

### Phase 9 --- Testing and hardening

- Run backend and frontend test suites.
- Run end-to-end synthetic scenarios.
- Test authorization boundaries.
- Test failure and recovery behavior.
- Review logs for accidental sensitive-data exposure.
- Validate clean installation from scratch.
- Fix critical usability and accessibility issues.

**Exit criteria:** Acceptance criteria in Section 16.4 are met.

### Phase 10 --- Deployment

- Attempt AWS Amplify-based deployment.
- Host FastAPI on a suitable separate AWS runtime.
- Configure database and persistent storage.
- Configure secrets, logs, HTTPS, and budgets.
- Run deployment smoke tests.
- If AWS is impractical, use Vercel + Render + Neon.

**Exit criteria:** Deployed application passes the same critical workflow tests as the local application.

---

## 19. Antigravity Implementation Instructions

Use this document as the project's source of truth while implementing.

### 19.1 Work incrementally

- Do not generate the entire application in one unreviewed code dump.
- Start by inspecting the existing workspace and repository.
- If files already exist, inspect them before changing or replacing them.
- Implement one phase at a time.
- After each phase, run tests and report what passed and failed.
- Keep the application runnable throughout development.
- Do not silently remove working functionality.
- Avoid unnecessary frameworks and dependencies.
- Do not introduce MCP, LangChain, or LangGraph unless a later explicit requirement justifies a change.

### 19.2 Required engineering behavior

- Use typed request and response models.
- Separate API routes from business logic.
- Keep agents small and independently testable.
- Use dependency injection for providers and services.
- Keep all secrets in environment variables or secret managers.
- Use migrations for schema changes.
- Add meaningful error handling.
- Add tests alongside implementation.
- Keep mock mode as a first-class supported mode.
- Document any deviation from this blueprint in `docs/decisions-and-assumptions.md`.

### 19.3 Before implementing a phase

Antigravity should:
1. Summarize the intended changes.
2. List files/modules to be created or modified.
3. Identify dependencies and configuration changes.
4. Implement the phase.
5. Run relevant tests and static checks.
6. Summarize completed work, test results, and remaining issues.

### 19.4 Do not make unsupported claims

Do not claim:
- OCR is implemented unless it is implemented and tested.
- Legal compliance has been achieved without a jurisdiction-specific review.
- ISO certification or compliance.
- Clinical validation of the rubric.
- AI outputs are guaranteed accurate.
- The application is production-ready merely because it runs locally.
- AWS deployment is entirely free.
- A mock result came from Groq.

---

## 20. Required Documentation

### Operator manual

Explain:
- Login and role-specific access.
- Dashboard and incident navigation.
- Creating and submitting an incident.
- Understanding operational flags and missing information.
- Reading agent outputs and SOP citations.
- Submitting a proposal for human review.
- Reviewer decisions.
- Reports and audit history.
- Mock mode and its limitations.
- Error and escalation procedures.

### Developer manual

Explain:
- Prerequisites and installation.
- Environment configuration.
- Local database setup.
- Migrations and seed data.
- Frontend and backend startup.
- Provider configuration.
- Mock mode.
- Agent architecture.
- RAG ingestion and index rebuild.
- CLI usage.
- Tests.
- API documentation.
- Deployment.
- Troubleshooting.

### AI interaction log

Store actual exported AI conversations in `ai_interaction_log/`. For each interaction, document:
- Date.
- AI tool/model where known.
- Purpose.
- Relevant prompt/task.
- What was accepted, modified, or rejected.
- Related files or implementation phase.

Do not invent conversation exports or share links. Add real share links only when created by the relevant AI platform.

---

## 21. Definition of Done

The project is complete when all of the following are true:

- [ ] Full-stack application runs locally.
- [ ] Mock provider works without API credentials.
- [ ] Groq provider can be configured securely.
- [ ] Five agents and orchestrator are implemented.
- [ ] Non-clinical rubric is documented and versioned.
- [ ] SOP management is Administrator-only at UI and API levels.
- [ ] SOP lifecycle and versioning work.
- [ ] Published SOP content is indexed in RAG.
- [ ] RAG citations identify exact SOP versions and sections/pages where available.
- [ ] Incident workflow is persisted and traceable.
- [ ] Human review is required before finalization.
- [ ] Audit trail and reports work.
- [ ] CLI is implemented and documented.
- [ ] Backend and frontend tests pass.
- [ ] Synthetic scenarios are included.
- [ ] Operator manual is complete.
- [ ] Developer manual is complete.
- [ ] Design decisions and assumptions are documented.
- [ ] Actual AI interaction transcripts are exported.
- [ ] AWS deployment has been attempted and evaluated.
- [ ] Fallback deployment path is documented and usable if required.
- [ ] No secrets or real personal/sensitive data are committed.

---

## 22. Final Project Principles

1. Human accountability comes before automation.
2. Use only approved, versioned SOP content for procedural grounding.
3. Make uncertainty and missing information visible.
4. Keep AI outputs reviewable and traceable.
5. Keep the mock provider fully functional.
6. Enforce access control in the backend.
7. Use synthetic data throughout development and demonstration.
8. Keep infrastructure replaceable and cost-aware.
9. Do not invent legal, clinical, or organizational requirements.
10. Document every meaningful design deviation.
