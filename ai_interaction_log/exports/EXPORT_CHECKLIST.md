# AI Interaction Exports Checklist (Manual User Action Required)

**Status:** Pending genuine user-supplied conversation exports and platform links.

To satisfy assignment disclosure rules cleanly **without fabricating transcripts or share links**, manually export your real sessions into this folder (`ai_interaction_log/exports/`) and record each item in [ai_interaction_log/README.md](../README.md):

## Required Exports & Links to Supply

- [ ] **Phase 0 / Specification & Blueprint Session:** Export the conversation used to establish `docs/project-blueprint.md`, architecture, and initial repository design (filename e.g. `phase0_specification.md` or `.json`), plus platform shareable link if supported.
- [ ] **Phases 1–6 / Backend, Agents, SOP & RAG Session(s):** Export the Antigravity conversation history covering backend foundation, mock/Groq provider abstraction, 5-agent orchestrator, SOP lifecycle, FAISS RAG, and workflow routes (`phase1_to_6_backend.md`), plus real platform link if available.
- [ ] **Phases 7–9 & Cleanup / Frontend, E2E, CLI & Readiness Session(s):** Export the Antigravity conversation history covering the React frontend, Playwright E2E hardening, `mw-sop` Typer CLI, manuals, and compliance cleanup (`phase7_to_9_fullstack.md`), plus real platform link if available.

## Required Metadata per Export (Add to `ai_interaction_log/README.md`)

For every real exported file placed in `ai_interaction_log/exports/`, record:
1. Date(s) of interaction
2. AI tool and model identifier (where known)
3. Purpose / implementation phase
4. Summary of prompts/tasks
5. What outputs were accepted, modified, or rejected during verification
6. Related files and verified shareable URL (only if created by your platform)
