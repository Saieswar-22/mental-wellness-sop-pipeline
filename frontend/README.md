# Frontend Application

React + TypeScript + Vite + Tailwind CSS web application for the Mental Wellness Crisis Response SOP Pipeline.

## Features Implemented (Phase 7)

- **Authentication & Session Management:** JWT login (`/login`), session persistence via `sessionStorage`, automatic expiry sign-out on `401`, and explicit handling for `403`, validation, and network errors.
- **Role-Based Access Control (UI usability + server-enforced backend authority):**
  - `administrator`: Dashboard, Incidents, Agent Executions, Administrator-only SOP Management (14-section editor, references, lifecycle transitions, immutable published versions, PDF export, RAG indexing), Reports, Audit Trail, Users, System Settings.
  - `incident_operator`: Role-scoped Dashboard (without `/api/reports/summary`), Incidents list, 4-step Incident Creation Wizard with draft saving, Incident Detail, Agent Executions.
  - `reviewer`: Dashboard, Incidents, Agent Executions, Human Review Workspace (queue, SOP context, mandatory rationale, confirmation dialog before Approve/Reject/Request Revision), Reports.
  - `auditor`: Read-only oversight across Dashboard, Incidents, Agent Executions, Reports, and Audit Trail.
- **Safety & Governance:** Prominent non-clinical procedural support labeling, mandatory human review gate notices, simulated mock output badges (`is_simulated`), and synthetic-data confirmation on intake.

## Environment & Development

Copy `.env.example` to `.env` if overriding the default Vite `/api` proxy (`http://localhost:8000`):

```bash
cd frontend
npm install
npm run dev
```

## Verification Commands

```bash
npm test
npm run build
```
